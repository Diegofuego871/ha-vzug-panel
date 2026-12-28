"""
Fragt ein Gerät regelmässig ab.

"getDeviceStatus" weckt das Gerät, die Meldungen nicht. Im Ruhezustand werden darum nur die Meldungen
jede Minute gelesen und der Status alle 5 Minuten.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
import logging
import re
import time
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed, UpdateFailedUnreachable
from homeassistant.util import dt as dt_util

from .api import LONGEST, READS, START_CONNECT, TIMEOUT, ApiError, AuthFailed, Client, Meta, NotSupported, Option, Stranger, Unreachable, clean, clean_lines, finite, parse_version, same_mac
from .const import DOMAIN
from .memory import Memory

_LOGGER = logging.getLogger(__name__)

ACTIVE, IDLE, PROBE = timedelta(seconds=30), timedelta(seconds=60), timedelta(minutes=5)
# So viele Fehlschläge hintereinander gelten noch als Aussetzer; die Geräte haben davon einige
MAX_FAILURES = 3
# So lange (Sekunden) kann ein Gerät nach unserer eigenen Anfrage wach sein; danach hat es jemand anders geweckt. Belegt sind rund 20
ROUSED = 120
# So oft muss es ruhig geschlafen haben, je Mal, das es wach angetroffen wurde. Eines, das von selbst aufwacht, sagt damit nichts
CALM = 12
# Einstellungen ändern sich selten von selbst: stündlich, dazu bei Beginn und Ende eines Programms und nach jeder Änderung
OPTIONS, OPTIONS_RETRY = timedelta(hours=1), timedelta(minutes=5)
UPDATE_IDLE, UPDATE_RUNNING, UPDATE_SETTLE = timedelta(hours=6), timedelta(seconds=10), timedelta(minutes=1)
# So lange nach einer Aktualisierung genauer hinsehen: das Gerät startet neu und versucht es teils nach Minuten nochmals
UPDATE_WINDOW = timedelta(minutes=30)
# Die Restzeit kommt in ganzen Minuten: kleinere Sprünge des Endes oder des vorgewählten Beginns sind Rundung
END_TOLERANCE = timedelta(minutes=2)
# Zustand des Programms, wenn das Gerät gerade nicht antwortet und vorher keines bekannt war
UNREAD = "unread"
# Mehr als drei Stellen sprengen jede Zeitrechnung
DURATION = re.compile(r"(\d{1,3})h(\d{1,3})(?!\d)", re.IGNORECASE)


def _version(value: Any) -> tuple[int, ...] | None:
    return tuple(vol.Schema([int])(value)) if value is not None else None


def _time(value: Any) -> datetime:
    found = dt_util.parse_datetime(value) if isinstance(value, str) else None
    if found is None or found.tzinfo is None:
        raise vol.Invalid("invalid time")
    return found


# Was `Appliance.async_keep` ablegt
KEPT = vol.Schema(
    {
        **{vol.Required(key): str for key in ("name", "model", "kind")}, **{vol.Required(key): vol.Any(None, str) for key in ("version", "note")},
        **{vol.Required(key): _version for key in ("api", "hh", "ai")}, vol.Required("eco"): {str: dict},
        vol.Required("note_at"): vol.Any(None, _time), vol.Required("contact"): _time,
    }
)

type VZugConfigEntry = ConfigEntry[Appliance]


@dataclass(slots=True)
class Readings:
    """Was ein Gerät zuletzt gemeldet hat."""

    program: str = "active"
    """Name des Programms, "standby" oder "active" (wach, ohne Programm)"""
    end: datetime | None = None
    status: str | None = None
    state: str | None = None
    note: str | None = None
    note_at: datetime | None = None
    eco: dict[str, Any] = field(default_factory=dict)
    selected: dict[str, Any] | None = None
    """Gewähltes oder laufendes Programm mit seinen Optionen, wie vom Gerät gemeldet"""
    starts: datetime | None = None
    """Beginn eines vorgewählten Programms"""
    errors: list[str] = field(default_factory=list)
    zh_mode: int | None = None
    notes: tuple[tuple[datetime, str], ...] = ()
    """Die letzten Meldungen der Maschine, neueste zuerst"""


def dated(notes: list[dict[str, Any]]) -> tuple[tuple[datetime, str], ...]:
    """Meldungen mit brauchbarem Zeitpunkt. Eine Maschine ohne Uhrzeit liefert auch unmögliche: sie zählen nicht und stören die anderen nicht."""
    found = []
    for item in notes:
        try:
            at = dt_util.parse_datetime(item["date"])
            if at is not None and at.tzinfo:
                found.append((dt_util.as_utc(at), clean_lines(item["message"])[:1000]))
        except ValueError, OverflowError:
            continue
    return tuple(found)


def remaining(status: dict[str, Any]) -> timedelta | None:
    """Restzeit aus {"ProgramEnd": {"End": "1h23"}}; leer oder null heisst: keine."""
    end = status.get("ProgramEnd")
    found = DURATION.match(str(end.get("End") or "")) if isinstance(end, dict) else None
    return timedelta(hours=int(found[1]), minutes=int(found[2])) or None if found else None


def counted(eco: dict[str, Any], before: dict[str, Any]) -> dict[str, Any]:
    """Ein Zähler, der auf 0 fällt oder fehlt, behält den letzten Stand: seine Rückkehr zählte das Energie-Dashboard sonst als Verbrauch."""
    if not eco:
        return before
    return eco | {key: part for key, part in before.items() if part.get("total") and not eco.get(key, {}).get("total")}


def failed(err: ApiError) -> UpdateFailed:
    """Ausgeschaltet ist der Normalfall: Home Assistant schreibt es als Information ins Log, andere Fehler als Fehler."""
    return (UpdateFailedUnreachable if isinstance(err, Unreachable) else UpdateFailed)(str(err))


def steady(at: datetime | None, before: datetime | None) -> datetime | None:
    """Auf die Minute genau, ohne zwischen zwei Minuten zu pendeln."""
    at = at.replace(second=0, microsecond=0) if at else None
    return before if at and before and abs(at - before) < END_TOLERANCE else at


def beginning(selected: dict[str, Any] | None, now: datetime) -> datetime | None:
    """Das Gerät meldet Sekunden ab der Abfrage."""
    delay = (selected or {}).get("starttime")
    seconds = (delay.get("act") or delay.get("set")) if isinstance(delay, dict) else None
    try:
        return now + timedelta(seconds=seconds) if finite(seconds) and seconds > 0 else None
    except OverflowError:
        return None


class Appliance(DataUpdateCoordinator[Readings]):
    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: Client, memory: Memory) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} appliance", update_interval=ACTIVE)
        self.client, self.memory = client, memory
        self.meta: Meta | None = None
        self.version: str | None = None
        self.programs: dict[int, str] | None = None
        """Wählbare Programme; None, bis sie gelesen sind"""
        self.start_delay = 0.0
        self.cleared = False
        """Ein Zähler wurde gelöscht: Nullen heissen jetzt nicht mehr "keine Daten", der alte Stand gilt nicht weiter"""
        self.options = Options(hass, entry, self)
        self.updates = Updates(hass, entry, self)
        self.device_id = ""
        self._asleep = False
        self._probed: datetime | None = None
        self._probes = 0
        self._failures = 0
        self._program_failures = 0
        self._program_pause: datetime | None = None
        """Bis dahin nicht nach dem Programm fragen"""
        self.contact: datetime | None = None
        """Letzte Antwort des Geräts"""
        self.present = False
        """Seit dem Start oder dem letzten Ausfall schon nach seinen Angaben gefragt"""
        self.woken: datetime | None = None
        """Zuletzt wach angetroffen, obwohl es ruhig schlief und wir es nicht geweckt haben: jemand war am Gerät"""
        self._naps = self._wakes = 0
        self._was_away = False
        self._strange = False
        self._serial: str | None = None
        """Nummer aus dem Status, nur zum Vergleichen: wechselt sie, antwortet vielleicht ein anderes Gerät. None: noch nicht gelesen"""

    def _check(self, mac: str) -> None:
        """Geräte können ihre Adresse im Heimnetz tauschen. Fremde Werte wären falsch, und Befehle gingen ans falsche Gerät."""
        known = self.config_entry.unique_id
        if known is None or same_mac(mac, known):
            self._strange = False
            return
        if not self._strange:
            self._strange = True
            _LOGGER.warning("Another appliance answers at the address of one V-ZUG appliance; it counts as unreachable until its own address is known")
        raise Stranger

    async def _identify(self) -> None:
        """Beginnt jede Verbindung. Ist das Gerät aus, kostet das nur einen kurzen Versuch; beim Start wartet Home Assistant darauf."""
        brief = self.last_exception is not None or not self.hass.is_running
        try:
            meta = await self.client.meta(attempts=1, connect=START_CONNECT if brief else TIMEOUT)
            self._check(meta.mac)
            meta.mac, self._serial = self.config_entry.unique_id or meta.mac, None
            await self.client.versions(meta)
            firmware = await self.client.firmware()
            self.version = str(firmware["SW"])[:LONGEST] if firmware.get("SW") else self.version
            meta.api = meta.api or parse_version(firmware.get("apiVersion"))
            self.meta = meta
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except ApiError as err:
            raise failed(err) from err

    @callback
    def async_keep(self) -> None:
        """Den Stand fürs Einrichten ohne Gerät merken (memory.py)."""
        if self.meta and self.data and self.contact:
            versions = {"api": self.meta.api, "hh": self.client.hh, "ai": self.client.ai}
            self.memory.async_keep(self.config_entry.entry_id, {
                "name": self.meta.name, "model": self.meta.model, "kind": self.meta.kind, "version": self.version, "eco": self.data.eco, "note": self.data.note,
                "note_at": self.data.note_at.isoformat() if self.data.note_at else None, "contact": self.contact.isoformat(),
                **{key: list(value) if value else None for key, value in versions.items()},
            })

    def recall(self) -> bool:
        """Das ausgeschaltete Gerät so einrichten, wie es zuletzt war. False, wenn darüber nichts Brauchbares bekannt ist."""
        mac = self.config_entry.unique_id
        try:
            kept = KEPT(self.memory.get(self.config_entry.entry_id))
        except vol.Invalid:
            return False
        if not mac:
            return False
        self.meta = Meta(mac, kept["name"], kept["model"], kept["kind"], kept["api"])
        self.client.hh, self.client.ai, self.version, self.contact = kept["hh"], kept["ai"], kept["version"], kept["contact"]
        self.data = Readings(eco=kept["eco"], note=kept["note"], note_at=kept["note_at"])
        self._was_away = True
        return True

    async def async_load_rest(self) -> None:
        """Alles, worauf beim Einrichten niemand warten soll. Die Entitäten kommen dazu, sobald sie bekannt sind."""
        await self.updates.async_refresh()
        await self.options.async_refresh()

    async def _async_update_data(self) -> Readings:
        if not self.present:
            await self._identify()
            self.present, self._probed = True, None
            self._program_failures, self._program_pause = 0, None
        try:
            data = await self._read()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except ApiError as err:
            self._failures += 1
            if self.data is None or not self.last_update_success or self._failures >= MAX_FAILURES or isinstance(err, Stranger):
                if self.last_update_success:
                    self.async_keep()
                # Ab jetzt nur noch kurz nachsehen, dafür oft: so ist es nach dem Einschalten bald wieder da
                self.present, self._was_away, self.update_interval = False, True, ACTIVE
                raise failed(err) from err
            return self.data
        self._failures, self.contact = 0, dt_util.utcnow()
        if self._was_away:
            self._was_away = False
            self.config_entry.async_create_background_task(self.hass, self.async_load_rest(), f"{DOMAIN} options")
        return data

    async def _read(self) -> Readings:
        now = dt_util.utcnow()
        old = self.data
        told = dated(await self.client.notifications())
        note, note_at = old.note if old else None, old.note_at if old else None
        fresh = False
        if told:
            fresh = told[0][0] != note_at
            note_at, note = told[0]
        # Eine neue Meldung heisst: am Gerät ist etwas geschehen, es ist jetzt ohnehin wach
        if old and self._asleep and self._probed and now - self._probed < PROBE and not fresh:
            return replace(old, note=note, note_at=note_at, notes=told)

        asked, probes = self._probed is None, self._probes
        undisturbed = old is not None and self._asleep and not self._was_away and not fresh and self.client.roused is not None and time.monotonic() - self.client.roused > ROUSED
        status = await self.client.status()
        if (serial := str(status.get("Serial") or "")) != self._serial:
            if self._serial is not None:
                self._check(await self.client.mac())
            self._serial = serial or self._serial or ""
        left = remaining(status)
        slept, self._asleep = self._asleep, status.get("Inactive") == "true"
        if undisturbed and self._asleep:
            self._naps += 1
        elif undisturbed:
            self._wakes += 1
            if self._naps >= CALM * self._wakes:
                self.woken = now
        if old and slept != self._asleep and not self._was_away:
            # Am Gerät kann jemand etwas verstellt haben, und mit dem Programm ändern sich die Zähler. Nach einem Ausfall liest `async_load_rest` ohnehin alles
            self.config_entry.async_create_background_task(self.hass, self.options.async_request_refresh(), f"{DOMAIN} options")
        if probes == self._probes:  # sonst hat inzwischen jemand neu gefragt: diese Antwort kann älter sein
            self._probed = now
        self.update_interval = IDLE if self._asleep else ACTIVE
        end = steady(now + left if left else None, old.end if old else None)
        program = clean(status.get("Program"))[:255] or ("standby" if self._asleep else "active")
        eco = await self.client.eco()
        if old and not self.cleared:
            eco = counted(eco, old.eco)
        elif eco:
            self.cleared = False
        state, selected, starts = await self._program(asked, old)
        return Readings(
            program, end, clean_lines(status.get("Status"))[:255] or None, state, note, note_at, eco,
            selected, starts, await self.client.errors(), self.client.zh_mode, told,
        )

    async def async_probe(self) -> None:
        """Jetzt alles neu lesen, auch wenn das Gerät schläft."""
        self._probed = None
        self._probes += 1
        await self.async_refresh()

    async def _program(self, asked: bool, old: Readings | None) -> tuple[str | None, dict[str, Any] | None, datetime | None]:
        """Zustand ("active", "timed", …; "idle" ohne Programm), Inhalt und vorgewählter Beginn. Nur neuere Geräte kennen ihn. Im Ruhezustand
        unnötig, ausser jemand hat gerade etwas gewählt: das Gerät meldet sich dann noch kurz als schlafend."""
        now, nothing = dt_util.utcnow(), (None, None, None)
        kept = (old.state, old.selected, old.starts) if old and old.selected else (UNREAD, None, None)
        waiting = bool(old and old.starts and now < old.starts)
        if self._asleep and not (asked and self.programs):
            return nothing
        if self._program_pause and now < self._program_pause:
            return kept if waiting else nothing
        try:
            program = await self.client.program()
        except AuthFailed:
            raise
        except NotSupported:
            self._program_pause = datetime.max.replace(tzinfo=UTC)
            return nothing
        except ApiError:
            self._program_failures += 1
            if self._program_failures >= MAX_FAILURES:
                self._program_pause = now + PROBE
            # Ein Aussetzer sagt nichts, und vor dem angesagten Beginn kann es nicht laufen: sonst gälte ein vorgewählter Start als laufendes Programm
            return kept if self._program_failures < MAX_FAILURES or waiting else nothing
        self._program_failures, self._program_pause = 0, None
        if not program:
            return "idle", None, None
        return str(program.get("status")), program, steady(beginning(program, dt_util.utcnow()), old.starts if old else None)


class Options(DataUpdateCoordinator[dict[str, Option]]):
    """Die Einstellungen des Geräts. Der erste Durchgang läuft im Hintergrund, er braucht rund 20 Anfragen."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, appliance: Appliance) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} options", update_interval=OPTIONS_RETRY)
        self._appliance = appliance
        self._failures = 0
        self.data = {}

    async def _async_update_data(self) -> dict[str, Option]:
        appliance = self._appliance
        assert appliance.meta
        if not appliance.present:
            return self.data  # ist es zurück, liest `async_load_rest` alles neu
        try:
            data = await appliance.client.options(appliance.meta.kind == "WA")
            if not data and self.data:
                raise ApiError("getCategories: empty answer")
            loaded = await self._programs()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except ApiError as err:
            self._failures += 1
            self.update_interval = OPTIONS_RETRY
            if not self.data or self._failures >= MAX_FAILURES:
                raise UpdateFailed(str(err)) from err
            return self.data
        self._failures = 0
        self.update_interval = OPTIONS if loaded else OPTIONS_RETRY
        # Rund 20 Anfragen: was jemand inzwischen geändert hat, ist jünger als das vorher Gelesene
        return {key: replace(option, value=old.value, read=old.read) if (old := self.data.get(key)) and old.read > option.read else option for key, option in data.items()}

    async def _programs(self) -> bool:
        if self._appliance.programs is not None:
            return True
        try:
            self._appliance.programs = await self._appliance.client.programs()
        except NotSupported:
            self._appliance.programs = {}
        except AuthFailed:
            raise
        except ApiError:
            return False  # die Einstellungen gibt es auch ohne Programme
        return True

    async def async_write(self, option: Option, value: str) -> None:
        new = await self._appliance.client.write(option, value)
        if option.key in self.data:
            self.async_set_updated_data({**self.data, option.key: replace(self.data[option.key], value=new, read=next(READS))})


@dataclass(slots=True)
class Firmware:
    installed: str | None = None
    status: dict[str, Any] = field(default_factory=dict)
    cloud: dict[str, Any] = field(default_factory=dict)

    @property
    def components(self) -> list[dict[str, Any]]:
        found = self.status.get("components")
        return [item for item in found if isinstance(item, dict)] if isinstance(found, list) else []

    @property
    def pending(self) -> list[str]:
        """Teile mit einer neueren Fassung: "AI" (Netzwerkmodul) und "HHG" (Gerät)."""
        return [name for name, key in (("AI", "isAIUpdateAvailable"), ("HHG", "isHHGUpdateAvailable")) if self.status.get(key)]


class Updates(DataUpdateCoordinator[Firmware]):
    """Software des Geräts und Verbindung zur Cloud. Nebensache: ein Fehler lässt den alten Stand stehen."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, appliance: Appliance) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} updates", update_interval=UPDATE_IDLE)
        self._appliance = appliance
        self._touched: datetime | None = None
        self.data = Firmware()

    @callback
    def async_touch(self) -> None:
        self._touched = dt_util.utcnow()

    async def _async_update_data(self) -> Firmware:
        appliance, old = self._appliance, self.data
        assert appliance.meta
        firmware = status = cloud = {}
        try:
            if appliance.present:
                firmware = await appliance.client.firmware()
                status = await appliance.client.update_status() if (appliance.meta.api or (0,)) >= (1, 7) else {}
                cloud = await appliance.client.cloud()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        installed = str(firmware["SW"])[:LONGEST] if firmware.get("SW") else old.installed or appliance.version
        if status.get("status") not in ("idle", None):
            self.async_touch()
        if not status and installed == old.installed:
            status = old.status
        data = Firmware(installed, status, cloud or old.cloud)
        if self._touched is None or dt_util.utcnow() - self._touched >= UPDATE_WINDOW:
            self.update_interval = UPDATE_IDLE  # auch wenn das Gerät mitten in einer Aktualisierung verschwunden ist
        elif status.get("status") not in ("idle", None):
            self.update_interval = UPDATE_RUNNING
        else:
            self.update_interval = UPDATE_SETTLE if data.pending or not firmware else UPDATE_IDLE
        appliance.version = installed
        # Mit der Geräteliste vergleichen: `_identify` kennt die neue Fassung schon
        registry = dr.async_get(self.hass)
        if installed and (device := registry.async_get(appliance.device_id)) and device.sw_version != installed:
            registry.async_update_device(device.id, sw_version=installed)
        return data

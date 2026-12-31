"""Einstellungen je Gerät und Routinen: Schema, Laden, Speichern. Eigener Store statt Optionen, damit eine Änderung nie laufende Abläufe abbricht."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from copy import deepcopy
import logging
import re
from typing import Any
from uuid import uuid4

import voluptuous as vol

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .const import STORE_SETTINGS
from .content import ALL, CONTENT, from_message
from .sounds import SOUNDS

_LOGGER = logging.getLogger(__name__)

EVENTS = ("done", "soon", "crease", "start")
# Was eine Routine schalten darf, und womit
ACTIONS = {
    "light": ("turn_on", "turn_off", "toggle"),
    "switch": ("turn_on", "turn_off", "toggle"),
    "input_boolean": ("turn_on", "turn_off", "toggle"),
    "fan": ("turn_on", "turn_off", "toggle"),
    "scene": ("turn_on",),
    "script": ("turn_on",),
    "automation": ("trigger",),
    "button": ("press",),
    "input_button": ("press",),
}


def _match(pattern: str) -> Any:
    def check(value: Any) -> str:
        # Zuerst der Typ: eine Liste statt eines Texts darf kein Serverfehler werden
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise vol.Invalid("invalid format")
        return value

    return check


CLOCK = _match(r"([01]\d|2[0-3]):[0-5]\d")
NOTIFY = _match(r"notify\.[a-z0-9_]+")
# Symbole für Kachel und Meldung, Namen aus Material Design Icons: die App zeichnet sie selbst, eigene Bilder kann sie so nicht färben
SYMBOLS = (
    "washing-machine", "tumble-dryer", "dishwasher", "stove", "microwave", "toaster-oven", "pot-steam", "fridge", "coffee-maker", "fan",
    "tshirt-crew", "hanger", "basket", "iron", "shoe-sneaker", "water", "spray-bottle", "silverware-fork-knife", "glass-wine", "snowflake",
)
COLOR = _match(r"#[0-9a-fA-F]{6}")
IDENT = _match(r"[0-9a-f]{32}")
NOTIFIES = vol.All([NOTIFY], vol.Length(max=20))
PLAYERS = vol.All([vol.All(cv.entity_id, cv.entity_domain("media_player"))], vol.Length(max=20))
ENTITY = vol.All(str, cv.entity_id)
# Türkontakt, Bewegungsmelder und Ähnliches: jemand war da, also nicht mehr erinnern
VISIT_DOMAINS = ("binary_sensor", "cover")
VISITS = vol.All([vol.All(str, cv.entity_id, cv.entity_domain(list(VISIT_DOMAINS)))], vol.Length(max=20))

# Jede Dauer ist frei wählbar. Nach 12 Stunden gilt ein Gerät als ausgeräumt (tracker.py), länger wartet nichts
MINUTES = vol.All(int, vol.Range(1, 720))
TIMES = vol.All(int, vol.Range(1, 100))

# Details der Fertig-Meldung; ihre Reihenfolge in den Einstellungen ist jene in der Meldung. Dieselben in DETAILS in settings-dialog.js (Test)
DETAILS = ("program", "duration", "time", "energy", "water")


def _from_earlier(value: Any) -> Any:
    """Bis 1.0.7 gab es nur "bar" (Balken und Restzeit) oder "time" (nur Restzeit), in 1.0.8 nur einen Hintergrund für beides."""
    if isinstance(value, dict) and "live_back" in value:
        value = {"live_back_done": value["live_back"], **value}
    if not isinstance(value, dict) or "live_style" not in value:
        return value
    style = vol.In(("bar", "time"))(value["live_style"])
    return ({"live_bar": "none"} if style == "time" else {}) | {key: item for key, item in value.items() if key != "live_style"}


DEVICE = vol.All(_from_earlier, vol.Schema(
    {
        # Anzeigename für Panel und Meldungen; leer heisst: der Name aus Home Assistant
        vol.Optional("name", default=""): vol.All(str, vol.Strip, vol.Length(max=60)),
        vol.Optional("kind", default="auto"): vol.In(("auto", "wash", "dry", "dish", "other")),
        vol.Optional("animation", default=True): bool,
        vol.Optional("show_end", default=True): bool,
        vol.Optional("show_usage", default=True): bool,
        vol.Optional("color", default="#0d9488"): COLOR,
        vol.Optional("symbol", default="auto"): vol.In(("auto", *SYMBOLS)),
        vol.Optional("push", default=False): bool,
        vol.Optional("recipients", default=list): NOTIFIES,
        vol.Optional("push_details", default=["program", "energy", "water"]): vol.All([vol.In(DETAILS)], vol.Unique()),
        vol.Optional("remind", default=False): bool,
        vol.Optional("remind_minutes", default=30): MINUTES,
        vol.Optional("remind_times", default=3): TIMES,
        vol.Optional("remind_unless", default=list): VISITS,
        # Ausräumen erkennen: Zeichen der Maschine (unloading.py) füllen das Protokoll, ein gewählter Sensor zählt wie der Tipp auf "Ausgeräumt"
        vol.Optional("detect", default=True): bool,
        vol.Optional("unloaded_by", default=list): VISITS,
        vol.Optional("quiet", default=False): bool,
        vol.Optional("quiet_from", default="22:00"): CLOCK,
        vol.Optional("quiet_to", default="07:00"): CLOCK,
        # Restlaufzeit anderer Geräte in der Fertig-Meldung: alle, auch später hinzugefügte, oder nur die gewählten
        vol.Optional("others", default=False): bool,
        vol.Optional("others_all", default=True): bool,
        vol.Optional("others_devices", default=list): vol.All([vol.All(str, vol.Length(min=1, max=64))], vol.Length(max=100)),
        vol.Optional("live", default=False): bool,
        vol.Optional("live_recipients", default=list): NOTIFIES,
        # Was die Live-Aktivität an welcher Stelle zeigt, siehe `live_payload`. Dieselben Werte in live.js
        vol.Optional("live_side", default="end"): vol.In(("end", "percent", "both")),
        vol.Optional("live_line", default="count"): vol.In(("count", "left", "program", "text")),
        vol.Optional("live_bar", default="fill"): vol.In(("fill", "drain", "none")),
        vol.Optional("live_back", default="plain"): vol.In(("plain", "color")),
        vol.Optional("live_back_done", default="plain"): vol.In(("plain", "color")),
        # Nach dem Ende: sofort weg, noch live_minutes lang oder bis ausgeräumt. "10" stammt aus Versionen bis 0.5.0
        vol.Optional("live_keep", default="for"): vol.All(vol.In(("0", "10", "for", "ack")), lambda value: "for" if value == "10" else value),
        vol.Optional("live_minutes", default=10): MINUTES,
        vol.Optional("paused", default=False): bool,
    }
))


def _action(step: dict[str, Any]) -> dict[str, Any]:
    if step["service"] not in ACTIONS.get(step["entity_id"].partition(".")[0], ()):
        raise vol.Invalid("action not allowed for this entity")
    return step


# message stammt aus Versionen bis 0.10.1 und wird zu content; leer heisst automatisch
SAID = {vol.Optional("content", default=list): CONTENT, vol.Optional("message", default=""): vol.All(str, vol.Length(max=300))}
# Nur in dieser Zeit läuft der Schritt, sonst wird er übersprungen; None heisst immer. Gilt über Mitternacht, etwa 22:00 bis 07:00
HOURS = {vol.Optional("hours", default=None): vol.Any(None, vol.Schema({vol.Required("from"): CLOCK, vol.Required("to"): CLOCK}))}
STEPS = {
    "push": vol.All(vol.Schema({vol.Required("type"): "push", vol.Required("targets"): vol.All(NOTIFIES, vol.Length(min=1)), **SAID, **HOURS}), from_message),
    "sound": vol.Schema(
        {
            vol.Required("type"): "sound",
            vol.Required("players"): vol.All(PLAYERS, vol.Length(min=1)),
            vol.Required("sound"): vol.In(tuple(SOUNDS)),
            vol.Optional("volume", default=35): vol.All(int, vol.Range(1, 100)),
            vol.Optional("repeat", default=1): vol.All(int, vol.Range(1, 5)),
            **HOURS,
        }
    ),
    "action": vol.All(vol.Schema({vol.Required("type"): "action", vol.Required("entity_id"): ENTITY, vol.Required("service"): str, **HOURS}), _action),
    "wait": vol.Schema({vol.Required("type"): "wait", vol.Required("minutes"): MINUTES}),
    "remind": vol.All(
        vol.Schema(
            {
                vol.Required("type"): "remind",
                vol.Required("targets"): vol.All(NOTIFIES, vol.Length(min=1)),
                **SAID,
                vol.Optional("minutes", default=30): MINUTES,
                vol.Optional("times", default=3): TIMES,
                vol.Optional("unless", default=list): VISITS,
                **HOURS,
            }
        ),
        from_message,
    ),
}
CONDITIONS = {
    "time": vol.Schema({vol.Required("type"): "time", vol.Required("from"): CLOCK, vol.Required("to"): CLOCK}),
    "home": vol.Schema({vol.Required("type"): "home"}),
    # Niemand da: Melder und Türen blieben ruhig, seit so vielen Minuten oder mit 0 seit dem Ende des Programms
    "quiet": vol.Schema({vol.Required("type"): "quiet", vol.Required("entities"): vol.All(VISITS, vol.Length(min=1)), vol.Optional("minutes", default=0): vol.Any(0, MINUTES)}),
    # Erst so viele Minuten nach dem Ende des Programms, vor dem Ende nach dem Start: alle Bedingungen werden dann geprüft
    "after": vol.Schema({vol.Required("type"): "after", vol.Required("minutes"): MINUTES}),
    # Mit minutes muss der Wert schon so lange gelten, mit since seit dem Ende des Programms (vor dem Ende: seit dem Start)
    "state": vol.Schema(
        {
            vol.Required("type"): "state", vol.Required("entity_id"): ENTITY, vol.Required("state"): vol.All(str, vol.Length(min=1, max=100)),
            vol.Optional("minutes", default=0): vol.Any(0, MINUTES), vol.Optional("since", default=False): bool,
        }
    ),
}


def _by_type(schemas: dict[str, Any]) -> Any:
    def check(value: Any) -> dict[str, Any]:
        kind = value.get("type") if isinstance(value, dict) else None
        if not isinstance(kind, str) or kind not in schemas:
            raise vol.Invalid("unknown type")
        return schemas[kind](value)

    return check


# Ein einzelner Schritt, wie ihn der Knopf "Testen" ausführt
STEP = _by_type(STEPS)
CONDITION_LIST = vol.All([_by_type(CONDITIONS)], vol.Length(max=10))
# Gruppe: ihre Schritte laufen einmal und danach, solange die Bedingungen gelten, höchstens times Mal wieder. "Erinnern" wiederholt sich schon selbst
GROUP = vol.Schema(
    {
        vol.Required("type"): "group",
        vol.Optional("minutes", default=30): MINUTES,
        vol.Optional("times", default=3): TIMES,
        # "after" nicht: hier bestimmt schon der Abstand, wann geprüft wird
        vol.Optional("conditions", default=list): vol.All([_by_type({kind: schema for kind, schema in CONDITIONS.items() if kind != "after"})], vol.Length(max=10)),
        vol.Required("steps"): vol.All([_by_type({kind: schema for kind, schema in STEPS.items() if kind != "remind"})], vol.Length(min=1, max=10)),
    }
)
ROUTINE = vol.Schema(
    {
        vol.Optional("id", default=lambda: uuid4().hex): IDENT,
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=60)),
        vol.Optional("enabled", default=True): bool,
        vol.Required("device_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("event"): vol.In(EVENTS),
        vol.Optional("minutes", default=10): MINUTES,
        vol.Optional("conditions", default=list): CONDITION_LIST,
        vol.Required("steps"): vol.All([_by_type({**STEPS, "group": GROUP})], vol.Length(min=1, max=20)),
    }
)


def flat_steps(routine: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Alle Schritte einer Routine, auch jene in Gruppen."""
    for step in routine["steps"]:
        yield step
        yield from step.get("steps", ())


def _keep_others(old: dict[str, Any], routine: dict[str, Any], options: dict[str, Any]) -> None:
    """Bis 0.10.1 hing die Restlaufzeit anderer Geräte auch an einem festen Text, sofern sie beim Gerät eingeschaltet war."""
    if routine["event"] != "done" or not options["others"]:
        return
    for before, step in zip(flat_steps(old), flat_steps(routine), strict=True):
        if step["type"] == "push" and before.get("message") and not before.get("content") and (devices := [ALL] if options["others_all"] else options["others_devices"]):
            step["content"] += ["\n", {"key": "others", "devices": list(devices)}]


def _renamed(routine: dict[str, Any], old: str, new: str) -> dict[str, Any]:
    """Dieselbe Routine mit neuer Kennung eines Geräts, auch in den Bausteinen der Meldungen."""
    routine = deepcopy(routine)
    if routine["device_id"] == old:
        routine["device_id"] = new
    for step in flat_steps(routine):
        for piece in step.get("content", ()):
            if isinstance(piece, dict) and "devices" in piece:
                piece["devices"] = [new if item == old else item for item in piece["devices"]]
    return routine


class Conflict(Exception):
    """Inzwischen anderswo geändert."""


class Settings:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_SETTINGS)
        self._lock = asyncio.Lock()
        self.devices: dict[str, dict[str, Any]] = {}
        self.routines: list[dict[str, Any]] = []
        self.order: list[str] = []
        # Reihenfolge der Bereiche im Panel, "" für Geräte ohne Bereich. Was fehlt, folgt der Reihenfolge von Home Assistant
        self.areas: list[str] = []
        self.rev = 0
        self._listeners: list[CALLBACK_TYPE] = []

    async def async_load(self) -> None:
        """Jeden Eintrag einzeln prüfen: ein beschädigter fällt weg, der Rest bleibt."""
        data = await self._store.async_load() or {}
        self.rev = data.get("rev", 0) if isinstance(data.get("rev"), int) else 0
        self.order = [item for item in data.get("order") or [] if isinstance(item, str)]
        self.areas = [item for item in data.get("areas") or [] if isinstance(item, str)]
        for key, value in (data.get("devices") or {}).items():
            try:
                self.devices[key] = DEVICE(value)
            except vol.Invalid:
                _LOGGER.warning("Damaged settings of one appliance were dropped; the defaults apply")
        for value in data.get("routines") or []:
            try:
                routine = ROUTINE(value)
                _keep_others(value, routine, self.device(routine["device_id"]))
                self.routines.append(routine)
            except vol.Invalid:
                _LOGGER.warning("One damaged routine was dropped")

    def device(self, device_id: str) -> dict[str, Any]:
        return self.devices.get(device_id) or DEVICE({})

    async def _save(self, devices: dict[str, Any], routines: list[dict[str, Any]], rev: int, order: list[str] | None = None, areas: list[str] | None = None) -> None:
        order, areas = self.order if order is None else order, self.areas if areas is None else areas
        # Erst schreiben, dann übernehmen: scheitert das Schreiben, gilt weiter der alte Stand
        await self._store.async_save({"rev": rev, "order": order, "areas": areas, "devices": devices, "routines": routines})
        self.devices, self.routines, self.rev, self.order, self.areas = devices, routines, rev, order, areas
        for listener in list(self._listeners):
            listener()

    @callback
    def async_listen(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Nach jedem Speichern."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_save_device(self, device_id: str, options: dict[str, Any], base: dict[str, Any] | None = None) -> None:
        """`base`: der Stand, von dem die Änderung ausging. Gilt inzwischen ein anderer, hat ihn jemand anderswo geändert."""
        async with self._lock:
            if base is not None and base != self.device(device_id):
                raise Conflict
            await self._save({**self.devices, device_id: options}, self.routines, self.rev)

    async def async_save_order(self, device_ids: list[str]) -> None:
        """Reihenfolge der Kacheln eines Bereichs. Die anderen Bereiche behalten ihre."""
        async with self._lock:
            await self._save(self.devices, self.routines, self.rev, [*(item for item in self.order if item not in device_ids), *device_ids])

    async def async_save_areas(self, areas: list[str]) -> None:
        """Reihenfolge der gezeigten Bereiche. Andere, etwa gerade ohne Gerät, behalten ihren Platz davor."""
        async with self._lock:
            await self._save(self.devices, self.routines, self.rev, areas=[*(item for item in self.areas if item not in areas), *areas])

    async def async_take_over(self, old: str, new: str) -> None:
        """Einstellungen und Routinen eines Geräts unter neuer Kennung weiterführen, falls es dort noch keine gibt."""
        async with self._lock:
            routines = [_renamed(item, old, new) for item in self.routines]
            if new in self.devices or (old not in self.devices and routines == self.routines):
                return
            devices = {
                (new if key == old else key): {**value, "others_devices": [new if item == old else item for item in value["others_devices"]]} for key, value in self.devices.items()
            }
            await self._save(devices, routines, self.rev + 1)

    async def async_save_routine(self, routine: dict[str, Any], rev: int) -> None:
        async with self._lock:
            if rev != self.rev:
                raise Conflict
            known = any(item["id"] == routine["id"] for item in self.routines)
            routines = [routine if item["id"] == routine["id"] else item for item in self.routines] if known else [*self.routines, routine]
            await self._save(self.devices, routines, self.rev + 1)

    async def async_delete_routine(self, routine_id: str, rev: int) -> None:
        async with self._lock:
            if rev != self.rev:
                raise Conflict
            await self._save(self.devices, [item for item in self.routines if item["id"] != routine_id], self.rev + 1)


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_SETTINGS).async_remove()

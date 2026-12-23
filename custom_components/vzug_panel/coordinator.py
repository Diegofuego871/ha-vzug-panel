"""
Fragt ein Gerät regelmässig ab.

Der Rhythmus stammt aus siku2/hass-vzug: "getDeviceStatus" weckt das Gerät, die Meldungen nicht. Im Ruhezustand werden darum nur die Meldungen
jede Minute gelesen und der Status alle 5 Minuten. Portions Copyright (c) 2023 Simon Berger, MIT License, see LICENSE-hass-vzug.txt.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ApiError, AuthFailed, Client, Meta, NotSupported
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

ACTIVE, IDLE, PROBE = timedelta(seconds=30), timedelta(seconds=60), timedelta(minutes=5)
# So viele Fehlschläge hintereinander gelten noch als Aussetzer; die Geräte haben davon einige
MAX_FAILURES = 3
# Die Restzeit kommt in ganzen Minuten: kleinere Sprünge des Endes sind Rundung
END_TOLERANCE = timedelta(minutes=2)
DURATION = re.compile(r"(\d+)h(\d+)", re.IGNORECASE)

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


def remaining(status: dict[str, Any]) -> timedelta | None:
    """Restzeit aus {"ProgramEnd": {"End": "1h23"}}; leer oder null heisst: keine."""
    end = status.get("ProgramEnd")
    found = DURATION.match(str(end.get("End") or "")) if isinstance(end, dict) else None
    return timedelta(hours=int(found[1]), minutes=int(found[2])) or None if found else None


class Appliance(DataUpdateCoordinator[Readings]):
    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: Client) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} appliance", update_interval=ACTIVE)
        self.client = client
        self.meta: Meta | None = None
        self.firmware: str | None = None
        self.device_id = ""
        self._asleep = False
        self._probed: datetime | None = None
        self._failures = 0
        self._program_failures = 0

    async def _async_setup(self) -> None:
        try:
            self.meta = await self.client.meta(attempts=1)
            self.firmware = await self.client.firmware()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except ApiError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_update_data(self) -> Readings:
        try:
            data = await self._read()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except ApiError as err:
            self._failures += 1
            if self.data is None or self._failures >= MAX_FAILURES:
                raise UpdateFailed(str(err)) from err
            return self.data
        self._failures = 0
        return data

    async def _read(self) -> Readings:
        now = dt_util.utcnow()
        old = self.data
        notes = await self.client.notifications()
        note, note_at = old.note if old else None, old.note_at if old else None
        fresh = False
        if notes and (at := dt_util.parse_datetime(notes[0]["date"])) and at.tzinfo:
            fresh = at != note_at
            note, note_at = notes[0]["message"], dt_util.as_utc(at)
        # Eine neue Meldung heisst: am Gerät ist etwas geschehen, es ist jetzt ohnehin wach
        if old and self._asleep and self._probed and now - self._probed < PROBE and not (fresh and old.note_at):
            return replace(old, note=note, note_at=note_at)

        status = await self.client.status()
        left = remaining(status)
        self._asleep = status.get("Inactive") == "true"
        self._probed = now
        self.update_interval = IDLE if self._asleep else ACTIVE
        end = now.replace(second=0, microsecond=0) + left if left else None
        if end and old and old.end and abs(end - old.end) < END_TOLERANCE:
            end = old.end
        program = str(status.get("Program") or "").strip() or ("standby" if self._asleep else "active")
        eco = await self.client.eco()
        return Readings(program, end, str(status.get("Status") or "").strip() or None, await self._program_status(), note, note_at, eco or (old.eco if old else {}))

    async def _program_status(self) -> str | None:
        """Nur neuere Geräte kennen ihn. Im Ruhezustand unnötig."""
        if self._asleep or self._program_failures >= MAX_FAILURES:
            return None
        try:
            state = await self.client.program_status()
        except AuthFailed:
            raise
        except NotSupported:
            self._program_failures = MAX_FAILURES
        except ApiError:
            self._program_failures += 1
        else:
            self._program_failures = 0
            return state
        return None

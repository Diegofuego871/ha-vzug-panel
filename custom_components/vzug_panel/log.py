"""
Protokoll je Maschine: Beginn, Ende, Programm, Verbrauch und wann ausgeräumt wurde. Nach einem Jahr verschwindet ein Eintrag von selbst.

Unbekanntes bleibt leer (None) und wird nie geschätzt. Lief Home Assistant nicht, stammt der Eintrag aus den letzten Meldungen der Maschine:
dann fehlen Beginn und Dauer.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import LOG_DAYS, STORE_LOG
from .devices import Machine
from .tracker import FINISHED, Tracker, parse, usage

_LOGGER = logging.getLogger(__name__)

# So weit liegen das erkannte Ende und die Meldung der Maschine zum selben Lauf höchstens auseinander
SAME_RUN = timedelta(minutes=15)
# Danach räumt die Laufverfolgung selbst auf: das hiess nie, dass jemand da war
EMPTIED_WITHIN = timedelta(hours=12)

TEXT = vol.Any(None, str)


def _stamp(value: Any) -> str:
    if parse(value) is None:
        raise vol.Invalid("invalid time")
    return value


ENTRY = vol.Schema(
    {
        vol.Required("id"): str, vol.Required("start"): vol.Any(None, _stamp), vol.Required("finished"): _stamp, vol.Required("emptied"): vol.Any(None, _stamp),
        vol.Required("program"): TEXT, vol.Required("energy"): TEXT, vol.Required("water"): TEXT, vol.Required("result"): vol.In(("done", "aborted")),
    }
)


class Log:
    def __init__(self, hass: HomeAssistant, tracker: Tracker) -> None:
        self.tracker = tracker
        self._store: Store[dict[str, list[dict[str, Any]]]] = Store(hass, 1, STORE_LOG)
        self._entries: dict[str, list[dict[str, Any]]] = {}
        self._pruned: datetime | None = None

    async def async_start(self) -> None:
        """Jeden Eintrag einzeln prüfen: ein beschädigter fällt weg, der Rest bleibt."""
        for key, items in (await self._store.async_load() or {}).items():
            for item in items if isinstance(items, list) else ():
                try:
                    self._entries.setdefault(key, []).append(ENTRY(item))
                except vol.Invalid:
                    _LOGGER.warning("One damaged entry of the log was dropped")
        self.tracker.async_listen(self._on_event)

    async def async_stop(self) -> None:
        # Sofort schreiben: ein verzögerter Termin legte die Datei nach dem Entfernen wieder an
        await self._store.async_save(self._entries)

    def entries(self, device_id: str) -> list[dict[str, Any]]:
        """Ältester zuerst."""
        return self._entries.get(device_id, [])

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(lambda: self._entries, 1)

    @callback
    def _add(self, device_id: str, **values: Any) -> None:
        entry = {"id": values["finished"], "start": None, "emptied": None, "program": None, "energy": None, "water": None, "result": "done", **values}
        self._entries[device_id] = sorted([*self.entries(device_id), entry], key=lambda item: parse(item["finished"]))
        self._save()

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if event in ("done", "ended", "aborted"):
            self._finished(event, machine, cycle)
        elif event == "noted" and (entry := self._current(machine, cycle)):
            # Der Status hat das Ende vor der Meldung verraten: jetzt ist der Verbrauch bekannt
            entry.update(program=cycle["last_program"] or entry["program"], energy=cycle["energy"], water=cycle["water"])
            self._save()
        elif event == "notes":
            self._fill(machine)
        elif event == "acknowledged" and (entry := self._current(machine, cycle)) and dt_util.utcnow() - parse(entry["finished"]) < EMPTIED_WITHIN:
            entry["emptied"] = dt_util.utcnow().isoformat()
            self._save()
        elif event == "tick":
            self._prune()

    def _current(self, machine: Machine, cycle: dict[str, Any]) -> dict[str, Any] | None:
        return next((item for item in reversed(self.entries(machine.id)) if item["id"] == cycle["finished"]), None)

    def _finished(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        now = dt_util.utcnow().isoformat()
        start = cycle["start"]
        if any(item["start"] == start for item in self.entries(machine.id)):
            start = None  # ein zweites Ende ohne gesehenen Beginn: der alte gehört zum vorigen Lauf
        if event == "aborted":
            self._add(machine.id, start=start, finished=now, program=cycle["program"], result="aborted")
            return
        # Verspätet bemerkt: es zählt die Zeit der Maschine, nicht die der Entdeckung
        finished = (cycle["last_finished"] if cycle["noted"] else cycle["end"] if event == "ended" else None) or cycle["finished"]
        values = {"energy": cycle["energy"], "water": cycle["water"]} if cycle["noted"] else {}
        self._add(machine.id, id=cycle["finished"], start=start, finished=finished, program=cycle["program"], **values)

    def _fill(self, machine: Machine) -> None:
        """Läufe nachtragen, die nur die Maschine selbst kennt."""
        limit = dt_util.utcnow() - timedelta(days=LOG_DAYS)
        for stamp, text in machine.readings.notes if machine.readings else ():
            known = [parse(item["finished"]) for item in self.entries(machine.id)]
            if stamp > limit and (found := FINISHED.search(text)) and not any(abs(at - stamp) < SAME_RUN for at in known):
                self._add(machine.id, finished=stamp.isoformat(), program=found["program"], **usage(text))

    def _prune(self) -> None:
        now = dt_util.utcnow()
        if self._pruned is not None and now - self._pruned < timedelta(days=1):
            return
        self._pruned, limit = now, now - timedelta(days=LOG_DAYS)
        kept = {key: [item for item in items if parse(item["finished"]) > limit] for key, items in self._entries.items()}
        kept = {key: items for key, items in kept.items() if items}
        if kept != self._entries:
            self._entries = kept
            self._save()


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_LOG).async_remove()

"""
Protokoll je Maschine: Beginn, Ende, Programm, Verbrauch und wann ausgeräumt wurde. Nach einem Jahr verschwindet ein Eintrag von selbst.

Unbekanntes bleibt leer (None). Geschätzt wird nur, wann ausgeräumt wurde, und `emptied_by` sagt woran (unloading.py). Lief Home Assistant nicht, stammt der Eintrag aus den letzten Meldungen der Maschine:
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

from .const import LOG_DAYS, LOG_MOST, MAX_AGE_MINUTES, STORE_LOG
from .devices import Machine
from .tracker import FINISHED, Tracker, parse, usage

_LOGGER = logging.getLogger(__name__)

# So weit liegen das erkannte Ende und die Meldung der Maschine zum selben Lauf höchstens auseinander
SAME_RUN = timedelta(minutes=15)
# So lange nach dem angesagten Ende kann die Meldung eines Laufs kommen, der ausser Reichweite zu Ende ging
LOST_WITHIN = timedelta(hours=6)
# Danach räumt die Laufverfolgung selbst auf: das hiess nie, dass jemand da war
EMPTIED_WITHIN = timedelta(hours=12)

TEXT = vol.Any(None, str)
# Woran das Ausräumen erkannt wurde, siehe unloading.py
SIGNS = ("tap", "crease", "off", "awake", "visit", "dryer", "next", "sensor")
# Eine Regung im Raum weicht einem späteren Zeichen vom Gerät: wer vorbeiging, hat nicht unbedingt ausgeräumt. Ein waches Gerät weicht den genauen
SURER = {"visit": ("awake", "off", "crease", "tap", "sensor"), "awake": ("off", "crease", "tap", "sensor")}


def _stamp(value: Any) -> str:
    if parse(value) is None:
        raise vol.Invalid("invalid time")
    return value


ENTRY = vol.Schema(
    {
        vol.Required("id"): str, vol.Required("start"): vol.Any(None, _stamp), vol.Required("finished"): _stamp, vol.Required("emptied"): vol.Any(None, _stamp),
        vol.Required("program"): TEXT, vol.Required("energy"): TEXT, vol.Required("water"): TEXT, vol.Required("result"): vol.In(("done", "aborted")),
        # Zeitpunkt der Meldung, die zu diesem Lauf gehört; daran wird sie wiedererkannt. Fehlt in Einträgen aus 0.4.0
        vol.Optional("note", default=None): vol.Any(None, _stamp),
        # Unerreichbar geworden: das Ende ist nur das angesagte, bis die Maschine es selbst meldet
        vol.Optional("lost", default=False): bool,
        # Fehlt in Einträgen bis 1.0.7: damals gab es nur den Tipp
        vol.Optional("emptied_by", default=None): vol.Any(None, vol.In(SIGNS)),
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
        entry = {"id": values["finished"], "start": None, "emptied": None, "program": None, "energy": None, "water": None, "result": "done", "note": None, "lost": False, "emptied_by": None, **values}
        self._entries[device_id] = sorted([*self.entries(device_id), entry], key=lambda item: parse(item["finished"]))[-LOG_MOST:]
        self._save()

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if event in ("done", "ended", "aborted"):
            self._finished(event, machine, cycle)
        elif event == "noted" and (entry := self.current(machine, cycle)) and parse(cycle["last_finished"]) - parse(entry["finished"]) < timedelta(minutes=MAX_AGE_MINUTES):
            # Der Status hat das Ende vor der Meldung verraten: jetzt ist der Verbrauch bekannt
            entry.update(note=cycle["note"], program=cycle["last_program"] or entry["program"], energy=cycle["energy"], water=cycle["water"])
            self._save()
        elif event == "notes":
            self._fill(machine)
        elif event == "acknowledged" and (entry := self.current(machine, cycle)):
            self.mark(entry, dt_util.utcnow(), "tap")
        elif event == "tick":
            self._prune()

    @callback
    def mark(self, entry: dict[str, Any], at: datetime, by: str) -> None:
        """Ausgeräumt, erkannt an `by`. Das früheste Zeichen gilt, ausser ein späteres ist sicherer."""
        finished, known = parse(entry["finished"]), parse(entry["emptied"])
        if entry["result"] != "done" or not finished <= at < finished + EMPTIED_WITHIN:
            return
        if known is None or at < known or by in SURER.get(entry["emptied_by"], ()):
            entry.update(emptied=at.isoformat(), emptied_by=by)
            self._save()

    @callback
    def unmark(self, entry: dict[str, Any]) -> None:
        entry.update(emptied=None, emptied_by=None)
        self._save()

    def current(self, machine: Machine, cycle: dict[str, Any]) -> dict[str, Any] | None:
        return next((item for item in reversed(self.entries(machine.id)) if item["id"] == cycle["finished"]), None)

    def _told(self, machine: Machine) -> list[tuple[datetime, dict[str, Any]]]:
        """Beendete Programme aus den Meldungen der Maschine, die noch zu keinem Eintrag gehören, ältestes zuerst."""
        limit, known = dt_util.utcnow() - timedelta(days=LOG_DAYS), {item["note"] for item in self.entries(machine.id)}
        notes = machine.readings.notes if machine.readings else ()
        return sorted(
            ((at, {"note": at.isoformat(), "program": found["program"], **usage(text)}) for at, text in notes if at > limit and at.isoformat() not in known and (found := FINISHED.search(text))),
            key=lambda item: item[0],
        )

    def _finished(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        now = dt_util.utcnow().isoformat()
        start = cycle["start"] if cycle["start_known"] else None
        if event == "aborted":
            # Ausser Reichweite zählt das angesagte Ende, nicht der Zeitpunkt, an dem wir aufgeben
            lost = machine.readings is None and cycle["end"] is not None
            self._add(machine.id, start=start, finished=cycle["end"] if lost else now, program=cycle["program"], result="aborted", lost=lost)
            return
        # Verspätet bemerkt: es zählt die Zeit der Maschine, nicht die der Entdeckung
        finished = (cycle["last_finished"] if cycle["noted"] else cycle["end"] if event == "ended" else None) or cycle["finished"]
        if start and (earlier := next(((at, values) for at, values in self._told(machine) if parse(start) < at < parse(finished) and not (cycle["noted"] and values["note"] == cycle["note"])), None)):
            # Seit dem Beginn ging schon ein anderes Programm zu Ende: der Beginn gehört zu jenem
            self._add(machine.id, finished=earlier[0].isoformat(), start=start, **earlier[1])
            start = None
        values = {"energy": cycle["energy"], "water": cycle["water"], "note": cycle["note"]} if cycle["noted"] else {}
        self._add(machine.id, id=cycle["finished"], start=start, finished=finished, program=cycle["program"], **values)

    def _fill(self, machine: Machine) -> None:
        """Läufe nachtragen, die nur die Maschine selbst kennt. Jede Meldung gehört zu genau einem Eintrag."""
        told, items = self._told(machine), self.entries(machine.id)
        # Zuerst, was genau passt (Einträge aus 0.4.0), damit die Suche in der Nähe es niemandem wegnimmt
        for at, values in told:
            if entry := next((item for item in items if item["note"] is None and parse(item["finished"]) == at), None):
                entry["note"] = values["note"]
                self._save()
        for at, values in self._told(machine):
            if entry := self._open(items, at):
                if entry["lost"]:
                    entry.update(finished=values["note"], result="done", lost=False)
                entry.update({key: value for key, value in values.items() if value is not None})
                items.sort(key=lambda item: parse(item["finished"]))
                self._save()
            else:
                self._add(machine.id, finished=values["note"], **values)
                items = self.entries(machine.id)

    @staticmethod
    def _open(items: list[dict[str, Any]], at: datetime) -> dict[str, Any] | None:
        """Der beobachtete Lauf ohne Meldung, zu dem diese passt."""
        for item in items:
            end = parse(item["finished"])
            if item["note"] is not None:
                continue
            if item["lost"] and (parse(item["start"]) or end - SAME_RUN) < at < end + LOST_WITHIN:
                return item
            if item["result"] == "done" and abs(end - at) < SAME_RUN:
                return item
        return None

    def _prune(self) -> None:
        now = dt_util.utcnow()
        if self._pruned is not None and now - self._pruned < timedelta(days=1):
            return
        self._pruned, limit = now, now - timedelta(days=LOG_DAYS)
        kept = {key: [item for item in items if parse(item["finished"]) > limit][-LOG_MOST:] for key, items in self._entries.items()}
        kept = {key: items for key, items in kept.items() if items}
        if kept != self._entries:
            self._entries = kept
            self._save()


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_LOG).async_remove()

"""
Erkennt, wann eine Maschine ausgeräumt wurde, auch ohne Tipp auf "Ausgeräumt". Füllt nur das Protokoll: Meldungen und Routinen richten sich
nicht danach, ein Irrtum würde sie sonst still abstellen.

Zeichen, vom genausten zum gröbsten:
- "tap": jemand hat "Ausgeräumt" getippt
- "crease": der Knitterschutz endete ohne seine Ankündigung, also hat jemand die Tür geöffnet oder ihn gestoppt
- "off": die Maschine ging nach dem Ende vom Netz (Wandschalter), die anderen nicht
- "visit": im Raum hat ein Türkontakt oder Melder ausgelöst, den der Nutzer für Erinnerungen gewählt hat
- "dryer": im selben Bereich startete der Tumbler. "next": die Maschine startete wieder. Beides ist eine Schranke: spätestens dann war sie leer
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .devices import Machine
from .log import EMPTIED_WITHIN, Log
from .tracker import CREASE_END, CREASING, DONE, FINISHED, Tracker, parse

# So lange muss eine Maschine weg sein, damit es kein Aussetzer ist
AWAY = timedelta(minutes=15)
# Verschwinden mehrere in dieser Zeit, liegt es am Netz
TOGETHER = timedelta(minutes=3)


class Unloading:
    def __init__(self, tracker: Tracker, log: Log, kind: Callable[[Machine], str]) -> None:
        self.tracker, self.log, self.kind = tracker, log, kind
        # Phase beim letzten Takt, für das Ende des Knitterschutzes
        self._phases: dict[str, str] = {}
        # Seit dem Start von Home Assistant schon erreicht: nur dann ist ihr Verschwinden beobachtet
        self._present: set[str] = set()
        self._outage: set[str] = set()

    @callback
    def async_start(self) -> None:
        self.tracker.async_listen(self._on_event)

    @callback
    def async_derive(self) -> None:
        """Ältere Einträge: was aus Beginn und Ende der Läufe folgt."""
        for key in self.tracker.machines:
            items = self.log.entries(key)
            for entry, following in zip(items, items[1:]):
                if entry["emptied"] is None and (start := parse(following["start"])):
                    self.log.mark(entry, start, "next")
        for machine in self.tracker.machines.values():
            for entry in self.log.entries(machine.id):
                if start := parse(entry["start"]):
                    self._moved_on(machine, start)

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if event == "start" and cycle["start_known"]:
            start = parse(cycle["start"])
            if items := self.log.entries(machine.id):
                self.log.mark(items[-1], start, "next")
            self._moved_on(machine, start)
        elif event == "visit" and (entry := self.log.current(machine, cycle)):
            self.log.mark(entry, dt_util.utcnow(), "visit")
        elif event == "tick":
            self._crease(machine, cycle)
            self._gone(machine, cycle)

    def _moved_on(self, dryer: Machine, start: datetime) -> None:
        """Ein Tumbler startet: die Wäsche kommt aus der einen Waschmaschine daneben, die gerade wartet. Warten zwei, lässt es sich nicht sagen."""
        if self.kind(dryer) != "dry" or dryer.area_id is None:
            return
        waiting = []
        for machine in self.tracker.machines.values():
            if machine.area_id != dryer.area_id or self.kind(machine) != "wash":
                continue
            entry = next((item for item in reversed(self.log.entries(machine.id)) if parse(item["finished"]) <= start), None)
            if entry and entry["result"] == "done" and start - parse(entry["finished"]) < EMPTIED_WITHIN and (entry["emptied"] is None or (entry["emptied_by"] and parse(entry["emptied"]) > start)):
                waiting.append(entry)
        if len(waiting) == 1:
            self.log.mark(waiting[0], start, "dryer")

    def _crease(self, machine: Machine, cycle: dict[str, Any]) -> None:
        before, now = self._phases.get(machine.id), cycle["phase"]
        self._phases[machine.id] = now
        if {before, now} != {CREASING, DONE} or machine.readings is None or not (entry := self.log.current(machine, cycle)):
            return
        if now == CREASING:
            # Er läuft weiter: in einer einzelnen Antwort fehlte nur der Status
            if entry["emptied_by"] == "crease":
                self.log.unmark(entry)
            return
        texts = [text for _, text in machine.readings.notes]
        # Neuste zuerst: steht die Ankündigung vor dem Ende des Programms, gehört sie zu diesem Lauf
        announced = next((bool(CREASE_END.search(text)) for text in texts if CREASE_END.search(text) or FINISHED.search(text)), True)
        if not announced and any(CREASE_END.search(text) for text in texts):
            self.log.mark(entry, dt_util.utcnow(), "crease")

    def _gone(self, machine: Machine, cycle: dict[str, Any]) -> None:
        key, contact = machine.id, machine.contact
        if machine.entry.state is not ConfigEntryState.LOADED:
            self._present.discard(key)
            return
        if machine.readings is not None:
            self._present.add(key)
            self._outage.discard(key)
            return
        if key not in self._present or contact is None:
            return
        if any(other.id != key and other.id in self._present and other.readings is None and other.contact and abs(other.contact - contact) < TOGETHER for other in self.tracker.machines.values()):
            self._outage.add(key)
        if key not in self._outage and cycle["phase"] in (CREASING, DONE) and dt_util.utcnow() - contact >= AWAY and (entry := self.log.current(machine, cycle)):
            self.log.mark(entry, contact, "off")

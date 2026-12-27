"""
Erkennt, wann eine Maschine ausgeräumt wurde, auch ohne Tipp auf "Ausgeräumt". Abschaltbar je Maschine (`detect`). Füllt nur das Protokoll: Meldungen und Routinen richten sich
nicht danach, ein Irrtum würde sie sonst still abstellen.

Zeichen, vom genausten zum gröbsten:
- "tap": jemand hat "Ausgeräumt" getippt
- "sensor": ein Sensor hat ausgelöst, den der Nutzer dafür gewählt hat (visits.py). Als einziges Zeichen wirkt es auch wie der Tipp
- "crease": der Knitterschutz endete ohne seine Ankündigung, also hat jemand die Tür geöffnet oder ihn gestoppt
- "off": die Maschine ging nach dem Ende vom Netz (Wandschalter), die anderen nicht
- "awake": die Maschine schlief nach dem Ende und ist wach, ohne dass wir sie geweckt haben (coordinator.py): Tür oder Taste
- "visit": im Raum hat ein Türkontakt oder Melder ausgelöst, den der Nutzer für Erinnerungen gewählt hat
- "dryer": im selben Bereich startete der Tumbler. "next": die Maschine startete wieder. Beides ist eine Schranke: spätestens dann war sie leer.
  War der Beginn nicht zu sehen, folgt er aus dem Ende und der üblichen Dauer desselben Programms
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from statistics import median
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .devices import Machine
from .log import EMPTIED_WITHIN, Log
from .settings import Settings
from .tracker import CREASE_END, CREASING, DONE, FINISHED, RUNNING, Tracker, parse

# So lange muss eine Maschine weg sein, damit es kein Aussetzer ist
AWAY = timedelta(minutes=15)
# Verschwinden mehrere in dieser Zeit, liegt es am Netz
TOGETHER = timedelta(minutes=3)


class Unloading:
    def __init__(self, tracker: Tracker, log: Log, settings: Settings, kind: Callable[[Machine], str]) -> None:
        self.tracker, self.log, self.settings, self.kind = tracker, log, settings, kind
        # Phase beim letzten Takt, für das Ende des Knitterschutzes
        self._phases: dict[str, str] = {}
        # Seit dem Start von Home Assistant schon erreicht: nur dann ist ihr Verschwinden beobachtet
        self._present: set[str] = set()
        self._outage: set[str] = set()
        # Beim letzten Takt nicht erreichbar
        self._absent: set[str] = set()

    @callback
    def async_start(self) -> None:
        self.tracker.async_listen(self._on_event)

    @callback
    def async_derive(self) -> None:
        """Ältere Einträge: was aus Beginn und Ende der Läufe folgt."""
        for key in self.tracker.machines:
            self._follow(key)
        for machine in self.tracker.machines.values():
            for entry in self.log.entries(machine.id):
                if start := self._began(machine.id, entry):
                    self._moved_on(machine, start)

    @callback
    def _mark(self, key: str, entry: dict[str, Any], at: datetime, by: str) -> None:
        if self.settings.device(key)["detect"]:
            self.log.mark(entry, at, by)

    @callback
    def _follow(self, key: str) -> None:
        items = self.log.entries(key)
        for entry, following in zip(items, items[1:]):
            if entry["emptied"] is None and (start := self._began(key, following)):
                self._mark(key, entry, start, "next")

    def _usual(self, key: str, program: str | None) -> timedelta | None:
        """Übliche Dauer dieses Programms auf dieser Maschine."""
        took = [
            (parse(item["finished"]) - parse(item["start"])).total_seconds()
            for item in self.log.entries(key) if item["start"] and item["result"] == "done" and program and item["program"] == program
        ]
        return timedelta(seconds=median(took)) if took else None

    def _began(self, key: str, entry: dict[str, Any]) -> datetime | None:
        """Beginn eines Laufs im Protokoll, nötigenfalls geschätzt."""
        if entry["start"] or entry["result"] != "done":
            return parse(entry["start"])
        usual = self._usual(key, entry["program"])
        return parse(entry["finished"]) - usual if usual else None

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if event in ("start", "resume") and cycle["phase"] == RUNNING:
            start, items = parse(cycle["start"]), self.log.entries(machine.id)
            if not cycle["start_known"] and (end := parse(cycle["end"])) and (usual := self._usual(machine.id, cycle["program"])):
                # Schon unterwegs angetroffen. Vor dem Ende des letzten Laufs kann er nicht begonnen haben: dann dauert er heute kürzer als sonst
                begun = end - usual
                start = begun if begun < start and not (items and begun < parse(items[-1]["finished"])) else start
            if items:
                self._mark(machine.id, items[-1], start, "next")
            self._moved_on(machine, start)
        elif event == "sensed" and (entry := self.log.current(machine, cycle)):
            self._mark(machine.id, entry, dt_util.utcnow(), "sensor")
        elif event == "visit" and (entry := self.log.current(machine, cycle)):
            self._mark(machine.id, entry, dt_util.utcnow(), "visit")
        elif event == "notes":
            items = self.log.entries(machine.id)
            for entry, following in zip(items, items[1:]) if machine.id in self._absent else ():
                if entry["emptied_by"] == "off" and following["start"] is None and parse(entry["emptied"]) < parse(following["finished"]):
                    self.log.unmark(entry)  # es lief weiter: nicht das Gerät war aus, nur seine Verbindung
            self._follow(machine.id)
        elif event == "tick":
            if (woken := machine.woken) and cycle["phase"] in (CREASING, DONE) and (entry := self.log.current(machine, cycle)):
                self._mark(machine.id, entry, woken, "awake")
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
                waiting.append((machine.id, entry))
        if len(waiting) == 1:
            self._mark(*waiting[0], start, "dryer")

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
            self._mark(machine.id, entry, dt_util.utcnow(), "crease")

    def _gone(self, machine: Machine, cycle: dict[str, Any]) -> None:
        key, contact = machine.id, machine.contact
        if machine.entry.state is not ConfigEntryState.LOADED:
            self._present.discard(key)
            return
        if machine.readings is not None:
            self._present.add(key)
            self._outage.discard(key)
            self._absent.discard(key)
            return
        self._absent.add(key)
        if key not in self._present or contact is None:
            return
        if any(other.id != key and other.id in self._present and other.readings is None and other.contact and abs(other.contact - contact) < TOGETHER for other in self.tracker.machines.values()):
            self._outage.add(key)
        if key not in self._outage and cycle["phase"] in (CREASING, DONE) and dt_util.utcnow() - contact >= AWAY and (entry := self.log.current(machine, cycle)):
            self._mark(machine.id, entry, contact, "off")

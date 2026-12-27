"""
Verfolgt den Lauf jeder Maschine und meldet Start, Ende, Knitterschutz-Ende und einen Takt.

Regeln (docs/CONCEPT.md "Laufverfolgung"):
- Fertig heisst: neue Meldung der Maschine mit "beendet" (am Zeitstempel erkannt), oder Status Knitterschutz, oder ein bestätigter Lauf bleibt im Standby.
- `end` treibt nur den Countdown. Es kommt einige Minuten zu früh.
- Nicht erreichbar ist keine Aussage: der Lauf bleibt, wie er ist.
- Der Lauf wird gespeichert. Nach einem Neustart wird nichts zweimal gemeldet und nichts, was älter als MAX_AGE_MINUTES ist.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from itertools import takewhile
import logging
import re
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import ABORT_MINUTES, MAX_AGE_MINUTES, STANDBY_HOLD, STORE_CYCLES
from .coordinator import UNREAD, Readings
from .devices import Machine, async_machines

_LOGGER = logging.getLogger(__name__)
# So genau kommen Erinnerungen und "bald fertig": im Minutentakt käme "alle 2 Minuten" bis zu eine Minute zu spät
TICK = timedelta(seconds=10)

# Texte der Maschine. Nur Deutsch ist belegt (Berichte von Nutzern); in anderen Sprachen bleibt der Standby als Rückfall
# "++" und "*+" probieren eine Lücke nur einmal: lauter Leerzeichen kosteten sonst über eine halbe Sekunde je Meldung
FINISHED = re.compile(r"^Programm\s++(?P<program>.{1,255}?)\s++beendet\b", re.IGNORECASE)
CREASE_END = re.compile(r"Knitterschutz endet", re.IGNORECASE)
CREASE = ("auflockern", "knitterschutz")
ENERGY = re.compile(r"Energie:\s*+(<?\s*+\d+(?:[.,]\d+)?)\s*kWh", re.IGNORECASE)
WATER = re.compile(r"Wasser:\s*+(<?\s*+\d+(?:[.,]\d+)?)\s*(?:l|ℓ)", re.IGNORECASE)

IDLE, RUNNING, CREASING, DONE = "idle", "running", "crease", "done"
type Listener = Callable[[str, Machine, dict[str, Any]], None]


def usage(text: str) -> dict[str, str | None]:
    """Verbrauch aus der Meldung: "Energie: 0,4kWh, Wasser: 102ℓ". Als Text, weil auch "<0,1" vorkommt."""
    energy, water = ENERGY.search(text), WATER.search(text)
    return {"energy": energy[1].replace(" ", "").replace(",", ".") if energy else None, "water": water[1].replace(" ", "").replace(",", ".") if water else None}


def new_cycle() -> dict[str, Any]:
    return {
        "phase": IDLE, "program": None, "start": None, "start_known": False, "end": None, "finished": None, "note": None, "noted": False, "rearmed": True, "acked": False,
        "energy": None, "water": None, "last_program": None, "last_finished": None, "soon": [], "seen": [], "remind": None, "later": None, "push_at": None, "live": None, "told": [],
    }


def parse(value: Any) -> datetime | None:
    found = dt_util.parse_datetime(value) if isinstance(value, str) else None
    return dt_util.as_utc(found) if found is not None and found.tzinfo is not None else None


class Tracker:
    def __init__(self, hass: HomeAssistant, on_change: Callable[..., None]) -> None:
        self.hass = hass
        self.machines: dict[str, Machine] = {}
        self.cycles: dict[str, dict[str, Any]] = {}
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_CYCLES)
        self._on_change = on_change
        self._listeners: list[Listener] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._holds: dict[str, CALLBACK_TYPE] = {}
        # Geräte, von denen seit dem Start schon Daten kamen: der erste Stand nach einem Neustart ist kein "gestartet"
        self._seen: set[str] = set()
        # Zuletzt nicht erreichbar: beginnt danach ein Lauf, ist sein Beginn nicht beobachtet
        self._away: set[str] = set()
        # Zeitpunkte aller Meldungen seit dem Start: was dazukommt, ist gerade erschienen, egal was die Uhr des Geräts sagt
        self._notes: dict[str, set[datetime]] = {}
        self._rebuilder = Debouncer(hass, _LOGGER, cooldown=2, immediate=False, function=self._refresh)

    def async_listen(self, listener: Listener) -> None:
        self._listeners.append(listener)

    async def async_start(self) -> None:
        data = await self._store.async_load() or {}
        for key, value in data.items():
            if isinstance(value, dict) and value.get("phase") in (IDLE, RUNNING, CREASING, DONE):
                self.cycles[key] = {**new_cycle(), **{k: v for k, v in value.items() if k in new_cycle()}}
        self.async_rebuild()
        self._unsubs = [
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._registry_changed),
            self.hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._registry_changed),
            async_track_time_interval(self.hass, self._tick, TICK),
        ]

    async def async_stop(self) -> None:
        self._rebuilder.async_shutdown()
        for unsub in (*self._unsubs, *self._holds.values()):
            unsub()
        self._unsubs, self._holds = [], {}
        # Sofort schreiben: ein verzögerter Termin legte die Datei nach dem Entfernen wieder an
        await self._store.async_save(self.cycles)

    @callback
    def _registry_changed(self, event: Event) -> None:
        self._rebuilder.async_schedule_call()

    @callback
    def _refresh(self) -> None:
        """Die Verzeichnisse melden jede Änderung im ganzen Haus: nur die eigenen zählen, auch die Reihenfolge der Bereiche."""
        if list(async_machines(self.hass).values()) != list(self.machines.values()):
            self.async_rebuild()

    @callback
    def async_rebuild(self) -> None:
        self.machines = async_machines(self.hass)
        # Entfernte und deaktivierte Geräte still aufräumen, sonst werden sie nach jedem Neustart weiter gemeldet
        for gone in set(self.cycles) - set(self.machines):
            del self.cycles[gone]
            self._notes.pop(gone, None)
            if unsub := self._holds.pop(gone, None):
                unsub()
        for key in self.machines:
            self.cycles.setdefault(key, new_cycle())
        for key in self.machines:
            self.async_evaluate(key)
        self.async_save()

    @callback
    def async_save(self) -> None:
        """Lauf geändert: speichern und das Panel benachrichtigen. Eine Sekunde ist kurz genug, dass ständige Änderungen das Schreiben nicht aufschieben."""
        self._store.async_delay_save(lambda: self.cycles, 1)
        self._on_change()

    # ----- Lesen -----

    def reachable(self, key: str) -> bool:
        return self.machines[key].readings is not None

    def contact(self, key: str) -> str | None:
        """Letzte Antwort eines Geräts, das nicht erreichbar ist."""
        contact = None if self.reachable(key) else self.machines[key].contact
        return contact.isoformat() if contact else None

    def status(self, key: str) -> str | None:
        readings = self.machines[key].readings
        return readings.status if readings else None

    # ----- Beurteilen -----

    @callback
    def async_evaluate(self, key: str) -> None:
        """Ein Gerät einzeln beurteilen; ein Fehler betrifft nur dieses Gerät."""
        machine = self.machines.get(key)
        if machine is None:
            return
        first, note = key not in self._seen, self.cycles[key]["note"]
        try:
            self._evaluate(key, machine, self.cycles[key])
            if machine.readings is not None and (first or note != self.cycles[key]["note"]):
                self._emit("notes", key)
        except Exception:
            _LOGGER.exception("The state of one V-ZUG appliance could not be evaluated")
        self._on_change(key)

    def _evaluate(self, key: str, machine: Machine, cycle: dict[str, Any]) -> None:
        now, readings = dt_util.utcnow(), machine.readings
        if readings is None:
            self._away.add(key)
            return  # nicht erreichbar oder am Wandschalter aus: keine Aussage
        for stamp, text in self._new_notes(key, cycle, readings):
            self._read_note(key, machine, cycle, readings, now, stamp, text)
        self._notes.setdefault(key, set()).update(at for at, _ in readings.notes)
        program, end = readings.program, readings.end
        standby = program == "standby"
        named = None if program in ("standby", "active") else program
        creasing = any(word in (readings.status or "").casefold() for word in CREASE)
        if readings.state == UNREAD and end is not None and cycle["phase"] != RUNNING and not creasing:
            return  # läuft oder ist nur vorgewählt? Das sagt eine der nächsten Abfragen
        first = key not in self._seen
        self._seen.add(key)
        watched = not first and key not in self._away
        self._away.discard(key)

        if not standby and (unsub := self._holds.pop(key, None)):
            unsub()
        if creasing and not standby:
            if cycle["phase"] == RUNNING:
                self._finish(key, machine, cycle, now)
            if cycle["phase"] in (IDLE, DONE) and not cycle["acked"]:
                cycle["phase"] = CREASING
                cycle["finished"] = cycle["finished"] or now.isoformat()
                self.async_save()
            return
        if cycle["phase"] == CREASING:
            cycle["phase"] = DONE
            self.async_save()
        # Nur die Restzeit belegt einen Lauf. Der Zustand des Programms (neuere Geräte) dient einzig dazu, einen vorgewählten Start nicht für einen zu halten
        running = not standby and end is not None and readings.state not in ("timed", "selected")
        if not running and not cycle["rearmed"]:
            cycle["rearmed"] = True
            self.async_save()

        if cycle["phase"] == RUNNING:
            if standby:
                self._hold(key, machine, cycle, now)
                return
            changed = {}
            if named and named != cycle["program"]:
                changed["program"] = named
            if end is not None and end.isoformat() != cycle["end"]:
                changed["end"] = end.isoformat()
            if changed:
                cycle.update(changed)
                self.async_save()
                self._emit("update", key)
            return
        if running and cycle["rearmed"]:
            keep = {k: cycle[k] for k in ("note", "energy", "water", "last_program", "last_finished", "live", "told")}
            cycle.clear()
            cycle.update(new_cycle(), **keep, phase=RUNNING, program=named, start=now.isoformat(), start_known=watched, end=end.isoformat() if end else None, rearmed=False)
            self.async_save()
            self._emit("resume" if first else "start", key)

    def _new_notes(self, key: str, cycle: dict[str, Any], readings: Readings) -> list[tuple[datetime, str]]:
        """
        Was seit der letzten Abfrage erschienen ist, ältestes zuerst: gleich nach dem Ende verlangt eine Maschine vielleicht noch Glanzmittel.
        Es zählt die Reihenfolge der Liste, denn die Uhr des Geräts kann falsch gehen.
        """
        previous, known = parse(cycle["note"]), self._notes.get(key, set())
        fresh = list(takewhile(lambda note: note[0] != previous and note[0] not in known, readings.notes))
        if key not in self._seen and len(fresh) == len(readings.notes):
            return fresh[:1]  # nichts Bekanntes darunter: die neuste ist nur der Ausgangspunkt
        # Von mehreren beendeten Programmen zählt das letzte, die anderen trägt das Protokoll nach. Ebenso beim Ende des Knitterschutzes
        ended = next((i for i, (_, text) in enumerate(fresh) if FINISHED.search(text)), len(fresh))
        fresh = fresh[:ended + 1]
        crease = next((i for i, (_, text) in enumerate(fresh) if CREASE_END.search(text)), None)
        return [note for i, note in enumerate(fresh) if i == crease or not CREASE_END.search(note[1])][::-1]

    def _read_note(self, key: str, machine: Machine, cycle: dict[str, Any], readings: Readings, now: datetime, stamp: datetime, text: str) -> None:
        previous, found = parse(cycle["note"]), FINISHED.search(text)
        # Kennung der Meldung bleibt der Zeitpunkt des Geräts, auch wenn er nicht stimmt
        told, live = stamp, key in self._seen and key not in self._away
        if live and (real := self._corrected(cycle, stamp, now, bool(found), readings.end is None)):
            stamp = real
        elif previous is not None and stamp <= previous and not (live and abs(now - stamp) <= timedelta(minutes=MAX_AGE_MINUTES)):
            return
        cycle["note"] = told.isoformat()
        if found:
            cycle.update(usage(text), last_program=found["program"], last_finished=stamp.isoformat())
        self.async_save()
        # Die erste je gesehene Meldung ist nur der Ausgangspunkt
        started = parse(cycle["start"]) if cycle["phase"] == RUNNING else None
        fresh = now - stamp <= timedelta(minutes=MAX_AGE_MINUTES) and (previous is not None or (started is not None and stamp >= started))
        if CREASE_END.search(text):
            if fresh:
                self._emit("crease", key)
            return
        if not found:
            return
        # Auch wenn schon ausgeräumt ist: sonst gälte dieselbe Wäsche ein zweites Mal als fertig
        ended = parse(cycle["finished"])
        acked = cycle["acked"] and cycle["phase"] == IDLE and ended is not None and stamp - ended <= timedelta(minutes=MAX_AGE_MINUTES)
        if (cycle["phase"] in (CREASING, DONE) or acked) and not cycle["noted"]:
            cycle["noted"] = True  # die Meldung zum Ende, das der Status schon verraten hat
            self._emit("noted", key)
            return
        if cycle["phase"] == RUNNING or fresh:
            cycle["program"] = found["program"]
            self._finish(key, machine, cycle, now, noted=True, tell=fresh)

    @staticmethod
    def _corrected(cycle: dict[str, Any], stamp: datetime, now: datetime, ended: bool, over: bool) -> datetime | None:
        """
        Der wirkliche Zeitpunkt einer eben erschienenen Meldung, wenn die Uhr des Geräts über eine Stunde falsch geht. None, wenn sie stimmt
        oder es sich nicht sagen lässt: eine verspätete Meldung liegt nahe beim angesagten Ende, eine falsche Uhr nicht. Zeigt das Gerät
        noch eine lange Restzeit (nicht `over`), gehört die Meldung wohl zum vorigen Programm.
        """
        wrong = timedelta(minutes=MAX_AGE_MINUTES)
        if abs(now - stamp) <= wrong:
            return None
        if cycle["phase"] == RUNNING and ended:
            start, end = parse(cycle["start"]), parse(cycle["end"])
            due = over or end is None or end - now <= timedelta(minutes=ABORT_MINUTES)
            if due and (stamp > now or (start and stamp < start) or (end and abs(now - end) < abs(stamp - end))):
                return now
        elif finished := parse(cycle["finished"]):
            waiting = cycle["phase"] in (CREASING, DONE) or cycle["acked"]
            end = parse(cycle["end"])
            if ended and end and abs(stamp - end) < abs(finished - end):
                return None
            recent = now - finished <= wrong or (cycle["phase"] == CREASING and not ended)
            if waiting and recent and abs(stamp - finished) > wrong and not (ended and cycle["noted"]):
                return min(now, finished) if ended else now
        return None

    def _hold(self, key: str, machine: Machine, cycle: dict[str, Any], now: datetime) -> None:
        """Standby nach einem Lauf: abwarten, ob es dabei bleibt. Ein einzelner Fehlwert der Abfrage ist kein Ende."""
        if key in self._holds:
            return
        end, start = parse(cycle["end"]), parse(cycle["start"])
        if end is not None and end - now > timedelta(minutes=ABORT_MINUTES):
            reason = "aborted"
        elif end is not None and now - end > timedelta(minutes=MAX_AGE_MINUTES):
            reason = "old"
        elif end is None and start is not None and now - start > timedelta(hours=6):
            reason = "old"  # nie ein Ende bekannt, Home Assistant war lange weg
        else:
            reason = "done"

        @callback
        def expired(_now: datetime) -> None:
            self._holds.pop(key, None)
            if cycle["phase"] != RUNNING or self.cycles.get(key) is not cycle:
                return
            if reason == "aborted":
                cycle.update(phase=IDLE, rearmed=True)
                self.async_save()
                self._emit("aborted", key)
            else:
                self._finish(key, machine, cycle, dt_util.utcnow(), tell=reason == "done")

        self._holds[key] = async_call_later(self.hass, STANDBY_HOLD, expired)

    def _finish(self, key: str, machine: Machine, cycle: dict[str, Any], now: datetime, *, noted: bool = False, tell: bool = True) -> None:
        if unsub := self._holds.pop(key, None):
            unsub()
        if cycle["phase"] != RUNNING:
            cycle["start_known"] = False  # dieser Lauf wurde nie beobachtet, der Beginn gehört zum vorigen
        cycle.update(phase=DONE, finished=now.isoformat(), noted=noted, acked=False, remind=None, later=None, push_at=None, soon=[], seen=[], rearmed=False)
        self.async_save()
        self._emit("done" if tell else "ended", key)

    @callback
    def async_acknowledge(self, key: str) -> bool:
        """"Ausgeräumt": Erinnerungen und Anzeige enden. Wirkt nur auf einen beendeten Lauf."""
        cycle = self.cycles.get(key)
        if cycle is None or cycle["phase"] not in (CREASING, DONE):
            return False
        cycle.update(phase=IDLE, acked=True, remind=None, later=None, push_at=None)
        self.async_save()
        self._emit("acknowledged", key)
        return True

    @callback
    def async_sensed(self, key: str) -> None:
        """Ein Sensor hat ausgelöst, den der Nutzer dafür gewählt hat: das zählt wie der Tipp auf "Ausgeräumt"."""
        if self.cycles[key]["phase"] in (CREASING, DONE):
            self._emit("sensed", key)
            self.async_acknowledge(key)

    @callback
    def async_visited(self, key: str) -> None:
        """Bei dieser Maschine hat nach dem Ende ein Türkontakt oder Melder ausgelöst."""
        self._emit("visit", key)

    @callback
    def _tick(self, now: datetime) -> None:
        for key in list(self.machines):
            cycle = self.cycles[key]
            finished, end = parse(cycle["finished"]), parse(cycle["end"])
            # Im Knitterschutz ausgeschaltet meldet sie dessen Ende nie
            if (cycle["phase"] == DONE or (cycle["phase"] == CREASING and not self.reachable(key))) and finished and now - finished > timedelta(hours=12):
                self.async_acknowledge(key)
            elif cycle["phase"] == RUNNING and end and now - end > timedelta(hours=6) and not self.reachable(key):
                # Seit Stunden weg und längst vorbei (Wandschalter): still beenden
                cycle.update(phase=IDLE, rearmed=True)
                self.async_save()
                self._emit("aborted", key)
            self._emit("tick", key)

    def _emit(self, event: str, key: str) -> None:
        machine, cycle = self.machines[key], self.cycles[key]
        for listener in self._listeners:
            try:
                listener(event, machine, cycle)
            except Exception:
                _LOGGER.exception("Handling '%s' of a V-ZUG appliance failed", event)


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_CYCLES).async_remove()

"""
Merkt sich, welche Türkontakte und Bewegungsmelder seit dem Ende eines Laufs ausgelöst haben: dann war jemand da und Erinnerungen entfallen.
Sensoren aus `unloaded_by` hat der Nutzer dafür gewählt, dass sie wie der Tipp auf "Ausgeräumt" zählen.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import STANDBY_HOLD
from .devices import Machine
from .settings import Settings, flat_steps
from .tracker import CREASING, DONE, Tracker, parse

ACTIVE = ("on", "open", "opening")
# So viel später als die Maschine selbst wissen wir höchstens von ihrem Ende. Wer daneben wartet, ist schneller
LATE = timedelta(seconds=STANDBY_HOLD)
MOTION_CLASSES = ("motion", "moving", "occupancy", "presence", "vibration")


def is_motion(state: State) -> bool:
    return state.attributes.get("device_class") in MOTION_CLASSES


class Visits:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings) -> None:
        self.hass, self.tracker, self.settings = hass, tracker, settings
        self._unsub: CALLBACK_TYPE | None = None
        self._unlisten: CALLBACK_TYPE = lambda: None
        self._watched: dict[str, set[str]] = {}
        # Davon jene, die für "jemand war bei der Maschine" stehen. Bedingungen von Routinen fragen oft nach ganz anderen Räumen
        self._near: dict[str, set[str]] = {}
        # Entität -> Geräte, die sie als ausgeräumt meldet, und wann sie zuletzt ausgelöst hat
        self._unloads: dict[str, set[str]] = {}
        self._fired: dict[str, datetime] = {}
        # Letzte beobachtete Regung je Entität. Nicht last_changed: das beginnt nach jedem Neustart und nach jedem Ausfall des Melders neu
        self._last: dict[str, datetime] = {}

    def anyone_now(self, entities: list[str]) -> bool:
        """Meldet gerade einer Bewegung? Eine offene Tür heisst nichts, sie kann seit Stunden offen stehen."""
        return any((state := self.hass.states.get(entity)) and state.state in ACTIVE and is_motion(state) for entity in entities)

    def anyone_since(self, entities: list[str], since: datetime) -> bool:
        return self.anyone_now(entities) or any(entity in self._last and self._last[entity] > since for entity in entities)

    def kept(self) -> dict[str, str]:
        return {entity: at.isoformat() for entity, at in self._last.items()}

    def recall(self, kept: Any) -> None:
        """Wer vor dem Neustart da war, zählt danach noch."""
        self._last = {entity: at for entity, value in kept.items() if (at := parse(value))} if isinstance(kept, dict) else {}

    @callback
    def async_start(self) -> None:
        self._unlisten = self.settings.async_listen(self._watch)
        self.tracker.async_listen(self._on_event)
        self._watch()

    @callback
    def async_stop(self) -> None:
        self._unlisten()
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _watch(self) -> None:
        """Entität -> Geräte, bei denen sie zählt. Nach jedem Speichern neu, weil die Auswahl geändert haben kann."""
        watched: dict[str, set[str]] = {}
        near: dict[str, set[str]] = {}
        unloads: dict[str, set[str]] = {}
        for key, options in self.settings.devices.items():
            for entity in options["unloaded_by"] if options["detect"] else ():
                watched.setdefault(entity, set()).add(key)
                unloads.setdefault(entity, set()).add(key)
            for entity in options["remind_unless"]:
                watched.setdefault(entity, set()).add(key)
                near.setdefault(entity, set()).add(key)
        for routine in self.settings.routines:
            steps = list(flat_steps(routine))
            for entity in (e for step in steps for e in step.get("unless", ())):
                near.setdefault(entity, set()).add(routine["device_id"])
            conditions = [*routine["conditions"], *(item for step in steps for item in step.get("conditions", ()))]
            for entity in (*(e for step in steps for e in step.get("unless", ())), *(e for item in conditions for e in item.get("entities", ()))):
                watched.setdefault(entity, set()).add(routine["device_id"])
        self._watched, self._near, self._unloads = watched, near, unloads
        if self._unsub:
            self._unsub()
        self._unsub = async_track_state_change_event(self.hass, list(watched), self._changed) if watched else None

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        # Nur ein echter Übergang: die Rückkehr eines Melders nach einem Ausfall ist kein Besuch
        unknown = (STATE_UNAVAILABLE, STATE_UNKNOWN)
        if new is None or old is None or old.state in unknown or new.state in unknown or (new.state in ACTIVE) == (old.state in ACTIVE):
            return
        entity = event.data["entity_id"]
        self._last[entity] = dt_util.utcnow()  # auch das Ende einer Bewegung: bis dahin war jemand da
        if new.state not in ACTIVE:
            return
        self._fired[entity] = dt_util.utcnow()
        for key in self._watched.get(entity, ()):
            cycle = self.tracker.cycles.get(key)
            if cycle and cycle["phase"] in (CREASING, DONE) and entity not in cycle["seen"]:
                cycle["seen"].append(entity)
                self.tracker.async_save()
                if key in self._near.get(entity, ()):
                    self.tracker.async_visited(key)
        for key in self._unloads.get(entity, ()):
            if key in self.tracker.machines:
                self.tracker.async_sensed(key)

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if event == "done" and any(machine.id in keys for keys in self._unloads.values()):
            # Erst wenn alle vom Ende wissen, sonst käme "Ausgeräumt" vor "Fertig"
            self.hass.loop.call_soon(self._already, machine.id)

    @callback
    def _already(self, key: str) -> None:
        """Ausgeräumt, bevor wir vom Ende wussten. Was die Maschine selbst als Ende meldet, ist die Grenze; im Knitterschutz erfahren wir es sofort."""
        cycle = self.tracker.cycles.get(key)
        if cycle is None or cycle["phase"] != DONE:
            return
        ended, since = parse(cycle["last_finished"]) if cycle["noted"] else None, dt_util.utcnow() - LATE
        if any(key in keys and entity in self._fired and self._fired[entity] >= max(ended or since, since) for entity, keys in self._unloads.items()):
            self.tracker.async_sensed(key)

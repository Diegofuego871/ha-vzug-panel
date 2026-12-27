"""Merkt sich, welche Türkontakte und Bewegungsmelder seit dem Ende eines Laufs ausgelöst haben: dann war jemand da und Erinnerungen entfallen."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .settings import Settings, flat_steps
from .tracker import CREASING, DONE, Tracker, parse

ACTIVE = ("on", "open", "opening")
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
        for key, options in self.settings.devices.items():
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
        self._watched, self._near = watched, near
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
        for key in self._watched.get(entity, ()):
            cycle = self.tracker.cycles.get(key)
            if cycle and cycle["phase"] in (CREASING, DONE) and entity not in cycle["seen"]:
                cycle["seen"].append(entity)
                self.tracker.async_save()
                if key in self._near.get(entity, ()):
                    self.tracker.async_visited(key)

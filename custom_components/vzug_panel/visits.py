"""Merkt sich, welche Türkontakte und Bewegungsmelder seit dem Ende eines Laufs ausgelöst haben: dann war jemand da und Erinnerungen entfallen."""

from __future__ import annotations

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .settings import Settings
from .tracker import CREASING, DONE, Tracker

ACTIVE = ("on", "open", "opening")


class Visits:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings) -> None:
        self.hass, self.tracker, self.settings = hass, tracker, settings
        self._unsub: CALLBACK_TYPE | None = None
        self._watched: dict[str, set[str]] = {}

    @callback
    def async_start(self) -> None:
        self.settings.on_change = self._watch
        self._watch()

    @callback
    def async_stop(self) -> None:
        self.settings.on_change = lambda: None
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _watch(self) -> None:
        """Entität -> Geräte, bei denen sie zählt. Nach jedem Speichern neu, weil die Auswahl geändert haben kann."""
        watched: dict[str, set[str]] = {}
        for key, options in self.settings.devices.items():
            for entity in options["remind_unless"]:
                watched.setdefault(entity, set()).add(key)
        for routine in self.settings.routines:
            for step in routine["steps"]:
                for entity in step.get("unless", ()):
                    watched.setdefault(entity, set()).add(routine["device_id"])
        self._watched = watched
        if self._unsub:
            self._unsub()
        self._unsub = async_track_state_change_event(self.hass, list(watched), self._changed) if watched else None

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        # Nur ein echter Übergang: die Rückkehr eines Melders nach einem Ausfall ist kein Besuch
        if new is None or new.state not in ACTIVE or old is None or old.state in (*ACTIVE, STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        entity = event.data["entity_id"]
        for key in self._watched.get(entity, ()):
            cycle = self.tracker.cycles.get(key)
            if cycle and cycle["phase"] in (CREASING, DONE) and entity not in cycle["seen"]:
                cycle["seen"].append(entity)
                self.tracker.async_save()

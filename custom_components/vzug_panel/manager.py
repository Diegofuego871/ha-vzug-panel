"""Hält Einstellungen, Laufverfolgung, Meldungen und Routinen zusammen und benachrichtigt offene Panels."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import DATA_PANELS_OPEN, SIGNAL_CHANGED
from .devices import as_dict
from .log import Log
from .memory import Memory
from .notifier import Notifier
from .routines import Routines
from .settings import Settings
from .tracker import Tracker
from .unloading import Unloading
from .visits import Visits

_CYCLE_KEYS = ("phase", "program", "start", "end", "finished", "energy", "water", "last_program", "last_finished")
_CARD_OPTIONS = ("color", "symbol", "animation", "show_end", "show_usage", "paused")


class Manager:
    def __init__(self, hass: HomeAssistant, version: str) -> None:
        self.hass, self.version = hass, version
        self.settings, self.memory = Settings(hass), Memory(hass)
        self.tracker = Tracker(hass, self.async_changed)
        self.log = Log(hass, self.tracker)
        self.notifier = Notifier(hass, self.tracker, self.settings)
        self.unloading = Unloading(self.tracker, self.log, self.settings, self.notifier.kind)
        self.visits = Visits(hass, self.tracker, self.settings)
        self.routines = Routines(hass, self.tracker, self.settings, self.notifier, self.visits)
        # Überlebt ein Neuladen der Integration: offene Panels bleiben sonst still auf dem alten Stand stehen
        self._panels: set[Callable[[dict[str, Any]], None]] = hass.data.setdefault(DATA_PANELS_OPEN, set())
        self._scheduled = False

    async def async_start(self) -> None:
        await self.settings.async_load()
        await self.memory.async_start()
        # Zuerst zuhören, dann verfolgen: der erste Stand nach einem Neustart kann schon ein Ende sein
        await self.log.async_start()
        self.unloading.async_start()
        self.notifier.async_start()
        await self.routines.async_start()
        self.visits.async_start()
        await self.tracker.async_start()
        self.unloading.async_derive()
        self.routines.async_resume()
        self.async_changed()

    async def async_stop(self) -> None:
        self.notifier.async_stop()
        self.visits.async_stop()
        await self.routines.async_stop()
        await self.tracker.async_stop()
        await self.log.async_stop()
        await self.memory.async_stop()

    @callback
    def async_subscribe(self, send: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        self._panels.add(send)
        return lambda: self._panels.discard(send)

    @callback
    def async_changed(self, device_id: str | None = None) -> None:
        """Mehrere Änderungen im selben Durchlauf ergeben eine Nachricht. `device_id`: es betrifft nur dieses Gerät."""
        async_dispatcher_send(self.hass, SIGNAL_CHANGED, device_id)
        if self._panels and not self._scheduled:
            self._scheduled = True
            self.hass.loop.call_soon(self._publish)

    @callback
    def _publish(self) -> None:
        self._scheduled = False
        if self._panels:
            data = self.snapshot()
            for send in list(self._panels):
                send(data)

    @callback
    def device(self, key: str) -> dict[str, Any]:
        """Stand und Einstellungen einer Maschine, wie das Panel sie braucht."""
        machine, cycle = self.tracker.machines[key], self.tracker.cycles[key]
        return {
            **as_dict(machine),
            "name": self.notifier.name(machine),
            "ha_name": machine.name,
            "kind": self.notifier.kind(machine),
            "guess": machine.kind,
            "reachable": self.tracker.reachable(key),
            "contact": self.tracker.contact(key),
            "status": self.tracker.status(key),
            **{name: cycle[name] for name in _CYCLE_KEYS},
            "options": self.settings.device(key),
        }

    @staticmethod
    def _visible(device: dict[str, Any], options: str) -> dict[str, Any]:
        """Was die Kachel zeigt. Jeder Benutzer kann es lesen: darum eine feste Auswahl, ohne Empfänger und ohne Angaben zum Gerät."""
        return {**{name: device[name] for name in ("name", "kind", "reachable", "contact", "status", *_CYCLE_KEYS)}, options: {name: device["options"][name] for name in _CARD_OPTIONS}}

    @callback
    def card(self, key: str) -> dict[str, Any]:
        """Für die Dashboard-Karte. "options" ist im Zustand vergeben."""
        return self._visible(self.device(key), "display")

    @classmethod
    def view(cls, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Der Stand für Benutzer ohne Administratorrechte: Kacheln in ihren Bereichen, keine Routinen und keine Empfänger."""
        return {
            "devices": [{**{name: device[name] for name in ("id", "area_id", "area")}, **cls._visible(device, "options")} for device in snapshot["devices"]],
            "version": snapshot["version"],
            "admin": False,
        }

    @callback
    def snapshot(self) -> dict[str, Any]:
        # Eigene Reihenfolge der Bereiche und innerhalb des Bereichs; was noch nie geordnet wurde, folgt danach wie in Home Assistant
        machines, own, areas = self.tracker.machines, self.settings.order, self.settings.areas
        shown = list(dict.fromkeys(m.area_id or "" for m in machines.values()))
        places = [*(item for item in areas if item in shown), *(item for item in shown if item not in areas)]
        keys = sorted(machines, key=lambda k: (places.index(machines[k].area_id or ""), own.index(k) if k in own else len(own)))
        return {"devices": [self.device(key) for key in keys], "routines": self.settings.routines, "rev": self.settings.rev, "version": self.version, "admin": True}

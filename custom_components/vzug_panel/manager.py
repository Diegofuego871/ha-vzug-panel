"""Hält Einstellungen, Laufverfolgung, Meldungen und Routinen zusammen und benachrichtigt offene Panels."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import DATA_PANELS_OPEN, SIGNAL_CHANGED
from .devices import as_dict
from .log import Log
from .notifier import Notifier
from .routines import Routines
from .settings import Settings
from .tracker import Tracker
from .visits import Visits

_CYCLE_KEYS = ("phase", "program", "start", "end", "finished", "energy", "water", "last_program", "last_finished")


class Manager:
    def __init__(self, hass: HomeAssistant, version: str) -> None:
        self.hass, self.version = hass, version
        self.settings = Settings(hass)
        self.tracker = Tracker(hass, self.async_changed)
        self.log = Log(hass, self.tracker)
        self.notifier = Notifier(hass, self.tracker, self.settings)
        self.visits = Visits(hass, self.tracker, self.settings)
        self.routines = Routines(hass, self.tracker, self.settings, self.notifier, self.visits)
        # Überlebt ein Neuladen der Integration: offene Panels bleiben sonst still auf dem alten Stand stehen
        self._panels: set[Callable[[dict[str, Any]], None]] = hass.data.setdefault(DATA_PANELS_OPEN, set())
        self._scheduled = False

    async def async_start(self) -> None:
        await self.settings.async_load()
        # Zuerst zuhören, dann verfolgen: der erste Stand nach einem Neustart kann schon ein Ende sein
        await self.log.async_start()
        self.notifier.async_start()
        self.routines.async_start()
        self.visits.async_start()
        await self.tracker.async_start()
        self.async_changed()

    async def async_stop(self) -> None:
        self.notifier.async_stop()
        self.visits.async_stop()
        await self.routines.async_stop()
        await self.tracker.async_stop()
        await self.log.async_stop()

    @callback
    def async_subscribe(self, send: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        self._panels.add(send)
        return lambda: self._panels.discard(send)

    @callback
    def async_changed(self) -> None:
        """Mehrere Änderungen im selben Durchlauf ergeben eine Nachricht."""
        async_dispatcher_send(self.hass, SIGNAL_CHANGED)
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
    def snapshot(self) -> dict[str, Any]:
        devices = []
        # Eigene Reihenfolge innerhalb des Bereichs; was noch nie geordnet wurde, folgt danach
        machines, own, places = self.tracker.machines, self.settings.order, list(dict.fromkeys(m.area_id for m in self.tracker.machines.values()))
        for key in sorted(machines, key=lambda k: (places.index(machines[k].area_id), own.index(k) if k in own else len(own))):
            machine = machines[key]
            cycle = self.tracker.cycles[key]
            devices.append(
                {
                    **as_dict(machine),
                    "name": self.notifier.name(machine),
                    "ha_name": machine.name,
                    "kind": self.notifier.kind(machine),
                    "guess": machine.kind,
                    "reachable": self.tracker.reachable(key),
                    "status": self.tracker.status(key),
                    **{name: cycle[name] for name in _CYCLE_KEYS},
                    "options": self.settings.device(key),
                }
            )
        return {"devices": devices, "routines": self.settings.routines, "rev": self.settings.rev, "version": self.version}

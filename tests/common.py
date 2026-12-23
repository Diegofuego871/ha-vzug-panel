"""Nachgestellte V-ZUG-Geräte: Entitäten mit denselben eindeutigen Kennungen wie siku2/hass-vzug."""

from __future__ import annotations

from datetime import timedelta
import itertools
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vzug_panel.const import DATA_MANAGER

_ids = itertools.count(1)


class Appliance:
    def __init__(self, hass: HomeAssistant, name: str = "Waschmaschine", model: str = "AdoraWash V6000") -> None:
        self.hass, self.prefix = hass, f"fc:1b:ff:00:00:{next(_ids):02x}"
        self.entry = MockConfigEntry(domain="vzug", title=name)
        self.entry.add_to_hass(hass)
        self.id = dr.async_get(hass).async_get_or_create(config_entry_id=self.entry.entry_id, identifiers={("vzug", self.prefix)}, name=name, model=model).id
        self.entities = {
            key: er.async_get(hass).async_get_or_create("sensor", "vzug", f"{self.prefix}-sensor-{key}", device_id=self.id, config_entry=self.entry).entity_id
            for key in ("program", "program_end", "status", "last_notification")
        }

    async def set(self, **values: Any) -> None:
        for key, value in values.items():
            attributes = {}
            if key == "last_notification":
                value, stamp = value
                attributes = {"timestamp": stamp.strftime("%Y-%m-%dT%H:%M:%SZ")}
            if key == "program_end" and value is not None and not isinstance(value, str):
                value = value.isoformat()
            self.hass.states.async_set(self.entities[key], value or "unknown", attributes)
        await self.hass.async_block_till_done()

    def add_state(self) -> None:
        """Neuere Geräte melden zusätzlich den Zustand des Programms."""
        self.entities["state"] = er.async_get(self.hass).async_get_or_create(
            "sensor", "vzug", f"{self.prefix}-program-main-program_state", device_id=self.id, config_entry=self.entry
        ).entity_id

    async def standby(self) -> None:
        await self.set(program_end=None, status=None, program="standby")

    async def run(self, minutes: int = 60, program: str = "40°C Buntwäsche") -> None:
        await self.set(program_end=dt_util.utcnow() + timedelta(minutes=minutes), program=program)

    async def note(self, text: str = "Programm 40°C Buntwäsche beendet – Energie: 0,4kWh, Wasser: 102ℓ") -> None:
        await self.set(last_notification=(text, dt_util.utcnow()))

    @property
    def cycle(self) -> dict[str, Any]:
        return self.hass.data[DATA_MANAGER].tracker.cycles[self.id]


async def advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    """Zeit in Minutenschritten vorstellen, damit auch der Minutentakt läuft."""
    while seconds > 0:
        step = min(60, seconds)
        freezer.tick(step)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
        seconds -= step


def record(hass: HomeAssistant, domain: str, service: str) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    async def handle(call: ServiceCall) -> None:
        calls.append(dict(call.data))

    hass.services.async_register(domain, service, handle)
    return calls

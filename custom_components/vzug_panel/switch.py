"""Schalter: Einstellungen des Geräts mit ein und aus."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import VZugConfigEntry
from .entity import OptionEntity, async_add_options

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_options(entry, async_add_entities, lambda option: option.type == "boolean" and option.alterable, OptionSwitch)


class OptionSwitch(OptionEntity, SwitchEntity):
    @property
    def is_on(self) -> bool | None:
        return {"true": True, "false": False}.get(self.option.value or "") if self.option else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._write("true")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._write("false")

"""Auswahl: Einstellungen des Geräts mit mehreren Möglichkeiten, dazu das Programm."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Appliance, VZugConfigEntry
from .entity import OptionEntity, VZugEntity, action, async_add_options, async_add_when

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    async_add_options(entry, async_add_entities, lambda option: option.type == "selection" and option.alterable, OptionSelect)
    async_add_when(entry, appliance.options, lambda: bool(appliance.programs), lambda: async_add_entities([ProgramSelect(appliance)]))


class OptionSelect(OptionEntity, SelectEntity):
    @property
    def options(self) -> list[str]:
        return self.option.options if self.option else []

    @property
    def current_option(self) -> str | None:
        return self.option.value if self.option and self.option.value in self.option.options else None

    async def async_select_option(self, option: str) -> None:
        await self._write(option)


class ProgramSelect(VZugEntity[Appliance], SelectEntity):
    """Wählt das Programm am Gerät. Es startet dadurch nicht."""

    _attr_translation_key = "program_select"

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance, "program-select")

    @property
    def options(self) -> list[str]:
        return list((self.appliance.programs or {}).values())

    @property
    def current_option(self) -> str | None:
        return (self.appliance.programs or {}).get((self.appliance.data.selected or {}).get("id", -1))

    @action
    async def async_select_option(self, option: str) -> None:
        program = next(key for key, name in (self.appliance.programs or {}).items() if name == option)
        await self.appliance.client.set_program({"id": program})
        await self.appliance.async_probe()

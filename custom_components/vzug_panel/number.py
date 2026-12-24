"""Regler: Einstellungen des Geräts mit Stufen, dazu der Startaufschub."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import finite
from .coordinator import Appliance, VZugConfigEntry
from .entity import OptionEntity, VZugEntity, async_add_options, async_add_when

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    async_add_options(entry, async_add_entities, lambda option: option.type == "range" and option.alterable, OptionNumber)
    async_add_when(entry, appliance.options, lambda: bool(appliance.programs), lambda: async_add_entities([StartDelay(appliance)]))


class OptionNumber(OptionEntity, NumberEntity):
    _attr_mode = NumberMode.SLIDER
    _attr_native_step = 1

    @property
    def native_min_value(self) -> float:
        return self.option.low if self.option else 0

    @property
    def native_max_value(self) -> float:
        return self.option.high if self.option else 100

    @property
    def native_value(self) -> float | None:
        try:
            return float(self.option.value or "") if self.option else None
        except ValueError:
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self._write(str(int(value)))


class StartDelay(VZugEntity[Appliance], NumberEntity):
    """Bleibt in Home Assistant, bis "An Gerät senden" gedrückt wird. 0 heisst sofort."""

    _attr_translation_key = "start_delay"
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_native_min_value = 0
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance, "start-delay")

    @property
    def native_max_value(self) -> float:
        limits = (self.appliance.data.selected or {}).get("starttime")
        most = limits.get("max") if isinstance(limits, dict) else None
        return max(most / 3600, 1) if finite(most) else 24

    @property
    def native_value(self) -> float:
        return self.appliance.start_delay

    async def async_set_native_value(self, value: float) -> None:
        self.appliance.start_delay = value
        self.async_write_ha_state()

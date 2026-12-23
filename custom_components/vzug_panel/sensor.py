"""Sensoren je Gerät: für Dashboards und Automatisierungen ausserhalb des Panels."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_MANAGER, DOMAIN, SIGNAL_CHANGED
from .coordinator import Appliance, Readings, VZugConfigEntry
from .tracker import CREASING, DONE, IDLE, RUNNING, parse

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class Description(SensorEntityDescription):
    value: Callable[[dict[str, Any], Readings], str | float | datetime | None]


def _total(part: str) -> Callable[[dict[str, Any], Readings], float | None]:
    def read(cycle: dict[str, Any], readings: Readings) -> float | None:
        values = readings.eco.get(part)
        total = values.get("total") if isinstance(values, dict) else None
        return total if isinstance(total, int | float) else None

    return read


SENSORS = (
    Description(key="status", translation_key="status", device_class=SensorDeviceClass.ENUM, options=[IDLE, RUNNING, CREASING, DONE], value=lambda c, r: c["phase"]),
    Description(key="program", translation_key="program", value=lambda c, r: c["program"] if c["phase"] != IDLE else None),
    Description(key="end", translation_key="end", device_class=SensorDeviceClass.TIMESTAMP, value=lambda c, r: parse(c["end"]) if c["phase"] == RUNNING else None),
    Description(key="message", translation_key="message", entity_category=EntityCategory.DIAGNOSTIC, value=lambda c, r: r.note[:255] if r.note else None),
    Description(
        key="energy", translation_key="energy", device_class=SensorDeviceClass.ENERGY, state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, value=_total("energy"),
    ),
    Description(
        key="water", translation_key="water", device_class=SensorDeviceClass.WATER, state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.LITERS, value=_total("water"),
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    waiting = list(SENSORS)

    @callback
    def add() -> None:
        # Einen Zähler gibt es erst, wenn das Gerät ihn meldet: ein Tumbler hat kein Wasser, andere senden im Ruhezustand nichts
        ready = [item for item in waiting if item.key not in ("energy", "water") or item.key in appliance.data.eco]
        for item in ready:
            waiting.remove(item)
        if ready:
            async_add_entities(Sensor(appliance, item) for item in ready)

    add()
    entry.async_on_unload(appliance.async_add_listener(add))


class Sensor(CoordinatorEntity[Appliance], SensorEntity):
    entity_description: Description
    _attr_has_entity_name = True

    def __init__(self, appliance: Appliance, description: Description) -> None:
        super().__init__(appliance)
        assert appliance.meta
        mac = dr.format_mac(appliance.meta.mac)
        self.entity_description = description
        self._attr_unique_id = f"{mac}-{description.key}"
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, mac)})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Der Lauf ändert sich auch ohne neue Werte, etwa durch "Ausgeräumt"
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CHANGED, self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> str | float | datetime | None:
        manager = self.hass.data.get(DATA_MANAGER)
        cycle = manager.tracker.cycles.get(self.coordinator.device_id) if manager else None
        return self.entity_description.value(cycle, self.coordinator.data) if cycle else None

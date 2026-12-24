"""Sensoren je Gerät: für Dashboards und Automatisierungen, auch ausserhalb des Panels."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import MATCH_ALL, EntityCategory, UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DATA_MANAGER, SIGNAL_CHANGED
from .coordinator import Appliance, Readings, Updates, VZugConfigEntry
from .entity import OptionEntity, VZugEntity, async_add_options, async_add_when
from .tracker import CREASING, DONE, IDLE, RUNNING, parse

PARALLEL_UPDATES = 0
DIAGNOSTIC = EntityCategory.DIAGNOSTIC
ZH_MODES = ("off", "display", "operate")
PROGRAM_STATES = ("active", "paused", "timed", "selected", "idle", "locked")

type Value = str | float | datetime | None


@dataclass(frozen=True, kw_only=True)
class Description(SensorEntityDescription):
    value: Callable[[dict[str, Any], Readings], Value]
    part: tuple[str, str] | None = None
    """Teil von "getEcoInfo": den Sensor gibt es erst, wenn das Gerät ihn meldet"""
    lasting: bool = False
    """Stimmt auch noch, wenn das Gerät ausgeschaltet ist"""


def _finite(value: Any) -> bool:
    try:
        return isinstance(value, int | float) and math.isfinite(value)
    except OverflowError:  # eine ganze Zahl, die keine Kommazahl mehr fasst
        return False


def _usage(key: str, part: str, item: str) -> Description:
    def read(cycle: dict[str, Any], readings: Readings) -> float | None:
        value = (readings.eco.get(part) or {}).get(item)
        return value if _finite(value) else None

    energy = part == "energy"
    return Description(
        key=key, translation_key=key, part=(part, item), value=read, lasting=True,
        device_class=SensorDeviceClass.ENERGY if energy else SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR if energy else UnitOfVolume.LITERS,
        # Nur der Zähler gehört in die Langzeitstatistik; Durchschnitt und letztes Programm sind keine Zähler
        state_class=SensorStateClass.TOTAL_INCREASING if item == "total" else None,
        entity_category=None if item == "total" else DIAGNOSTIC,
        suggested_display_precision=1,
    )


def _start(cycle: dict[str, Any], readings: Readings) -> datetime | None:
    """Beginn eines vorgewählten Programms; das Gerät meldet Sekunden ab der Abfrage."""
    delay = (readings.selected or {}).get("starttime")
    seconds = (delay.get("act") or delay.get("set")) if isinstance(delay, dict) else None
    try:
        return (readings.read_at + timedelta(seconds=seconds)).replace(second=0, microsecond=0) if readings.read_at and _finite(seconds) and seconds > 0 else None
    except OverflowError:
        return None


def _level(key: str, item: str) -> Description:
    def read(cycle: dict[str, Any], readings: Readings) -> str | float | None:
        value = (readings.selected or {}).get(item)
        if isinstance(value, dict):
            value = value.get("act", value.get("set"))
        return value if isinstance(value, str | int | float) and not isinstance(value, bool) else None

    return Description(key=key, translation_key=key, entity_category=DIAGNOSTIC, value=read)


SENSORS = (
    Description(key="status", translation_key="status", device_class=SensorDeviceClass.ENUM, options=[IDLE, RUNNING, CREASING, DONE], value=lambda c, r: c["phase"]),
    Description(key="program", translation_key="program", value=lambda c, r: c["program"] if c["phase"] != IDLE else None),
    Description(key="end", translation_key="end", device_class=SensorDeviceClass.TIMESTAMP, value=lambda c, r: parse(c["end"]) if c["phase"] == RUNNING else None),
    Description(key="message", translation_key="message", entity_category=DIAGNOSTIC, lasting=True, value=lambda c, r: r.note[:255] if r.note else None),
    Description(
        key="zh_mode", translation_key="zh_mode", device_class=SensorDeviceClass.ENUM, options=list(ZH_MODES), entity_category=DIAGNOSTIC,
        value=lambda c, r: ZH_MODES[r.zh_mode] if r.zh_mode is not None else None,
    ),
    _usage("energy", "energy", "total"),
    _usage("energy_program", "energy", "program"),
    _usage("energy_average", "energy", "average"),
    _usage("energy_last_month", "energy", "lastMonth"),
    _usage("energy_last_year", "energy", "lastYear"),
    _usage("water", "water", "total"),
    _usage("water_program", "water", "program"),
    _usage("water_average", "water", "average"),
)
PROGRAM = (
    Description(
        key="program_state", translation_key="program_state", device_class=SensorDeviceClass.ENUM, options=list(PROGRAM_STATES), entity_category=DIAGNOSTIC,
        value=lambda c, r: r.state if r.state in PROGRAM_STATES else "idle",
    ),
    Description(key="program_start", translation_key="program_start", device_class=SensorDeviceClass.TIMESTAMP, entity_category=DIAGNOSTIC, value=_start),
)
LEVELS = (
    _level("fill_level_a", "fillLevelA"), _level("fill_level_b", "fillLevelB"), _level("optidos_level_a", "optidosLevelA"), _level("optidos_level_b", "optidosLevelB"),
)


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    waiting = list(SENSORS)

    @callback
    def add() -> None:
        # Einen Zähler gibt es erst, wenn das Gerät ihn meldet: ein Tumbler hat kein Wasser, andere senden im Ruhezustand nichts
        ready = [item for item in waiting if item.part is None or item.part[1] in (appliance.data.eco.get(item.part[0]) or {})]
        for item in ready:
            waiting.remove(item)
        if ready:
            async_add_entities(Sensor(appliance, item) for item in ready)

    add()
    async_add_entities([Card(appliance)])
    entry.async_on_unload(appliance.async_add_listener(add))
    assert appliance.meta
    program = (*PROGRAM, *(LEVELS if appliance.meta.kind == "WA" else ()))
    async_add_when(entry, appliance.options, lambda: bool(appliance.programs), lambda: async_add_entities(Sensor(appliance, item) for item in program))
    async_add_when(entry, appliance.updates, lambda: bool(appliance.updates.data.cloud), lambda: async_add_entities([Cloud(appliance)]))
    async_add_options(entry, async_add_entities, lambda o: o.type == "status" or (not o.alterable and o.type in ("range", "selection")), OptionSensor)


class Sensor(VZugEntity[Appliance], SensorEntity):
    entity_description: Description

    def __init__(self, appliance: Appliance, description: Description) -> None:
        super().__init__(appliance, appliance, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return self.entity_description.lasting or super().available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Der Lauf ändert sich auch ohne neue Werte, etwa durch "Ausgeräumt"
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CHANGED, self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> Value:
        manager = self.hass.data.get(DATA_MANAGER)
        cycle = manager.tracker.cycles.get(self.appliance.device_id) if manager else None
        return self.entity_description.value(cycle, self.appliance.data) if cycle else None


class Card(VZugEntity[Appliance], SensorEntity):
    """Trägt alles, was die Dashboard-Karte zeigt. Zustände sieht jeder Benutzer, darum steht nur darin, was die Kachel zeigt."""

    _attr_translation_key = "card"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [IDLE, RUNNING, CREASING, DONE]
    _attr_entity_category = DIAGNOSTIC
    # Nur für die Anzeige im Moment, der Verlauf steht in den anderen Sensoren
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance, "card")

    @property
    def available(self) -> bool:
        """Auch ohne Antwort des Geräts: die Karte zeigt dann wie das Panel "nicht erreichbar"."""
        return self._known

    @property
    def _known(self) -> bool:
        manager = self.hass.data.get(DATA_MANAGER)
        return manager is not None and self.appliance.device_id in manager.tracker.cycles and self.appliance.device_id in manager.tracker.machines

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_CHANGED, self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> str | None:
        return self.hass.data[DATA_MANAGER].tracker.cycles[self.appliance.device_id]["phase"] if self._known else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self.hass.data[DATA_MANAGER].card(self.appliance.device_id) if self._known else None


class Cloud(VZugEntity[Updates], SensorEntity):
    _attr_translation_key = "cloud"
    _attr_entity_category = DIAGNOSTIC

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance.updates, "cloud")

    @property
    def native_value(self) -> str | None:
        cloud = self.coordinator.data.cloud
        return "disabled" if cloud.get("enabled") is False else str(cloud["status"])[:255] if cloud.get("status") else None


class OptionSensor(OptionEntity, SensorEntity):
    @property
    def native_value(self) -> str | None:
        return self.option.value[:255] if self.option and self.option.value else None

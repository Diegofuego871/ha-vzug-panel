"""Ja oder Nein: Fehler am Gerät, Optionen des gewählten Programms, nur lesbare Einstellungen."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Appliance, VZugConfigEntry
from .entity import OptionEntity, VZugEntity, async_add_options, async_add_when

PARALLEL_UPDATES = 0

# Optionen eines Programms je Art des Geräts, wie sie "getProgram" nennt
FLAGS = {
    "GS": {
        "energySaving": "energy_saving", "partialload": "partial_load", "optiStart": "opti_start", "steamfinish": "steam_finish",
        "rinsePlus": "rinse_plus", "dryPlus": "dry_plus",
    },
    "WA": {"addWash": "add_wash"},
}


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    assert appliance.meta
    flags = FLAGS.get(appliance.meta.kind, {})
    async_add_entities([Connection(appliance)])
    if appliance.client.hh_supports(1, 5):
        async_add_entities([Errors(appliance)])
    async_add_when(entry, appliance.options, lambda: bool(appliance.programs), lambda: async_add_entities(Flag(appliance, key, name) for key, name in flags.items()))
    async_add_options(entry, async_add_entities, lambda option: option.type == "boolean" and not option.alterable, OptionBinarySensor)


class Connection(VZugEntity[Appliance], BinarySensorEntity):
    """Antwortet das Gerät? Der Zeitpunkt der letzten Antwort steht nur dabei, solange es weg ist: sonst änderte er sich alle 30 Sekunden."""

    _attr_translation_key = "connection"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance, "connection")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.appliance.last_update_success

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        contact = self.appliance.contact
        return {"last_contact": contact.isoformat()} if contact and not self.is_on else None


class Errors(VZugEntity[Appliance], BinarySensorEntity):
    _attr_translation_key = "errors"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance, "errors")

    @property
    def is_on(self) -> bool:
        return bool(self.appliance.data.errors)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        return {"codes": self.appliance.data.errors}


class Flag(VZugEntity[Appliance], BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, appliance: Appliance, key: str, translation_key: str) -> None:
        super().__init__(appliance, appliance, f"program-{key}")
        self._key = key
        self._attr_translation_key = translation_key

    @property
    def is_on(self) -> bool | None:
        value = (self.appliance.data.selected or {}).get(self._key)
        if isinstance(value, dict):
            value = value.get("act", value.get("set"))
        return value if isinstance(value, bool) else None


class OptionBinarySensor(OptionEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        return {"true": True, "false": False}.get(self.option.value or "") if self.option else None

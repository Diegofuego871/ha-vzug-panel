"""Software des Geräts: anzeigen, ob es eine neuere gibt, und installieren."""

from __future__ import annotations

from typing import Any

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import Appliance, Updates, VZugConfigEntry
from .entity import VZugEntity, action, async_add_when

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    async_add_when(entry, appliance.updates, lambda: bool(appliance.updates.data.status), lambda: async_add_entities([FirmwareUpdate(appliance)]))


class FirmwareUpdate(VZugEntity[Updates], UpdateEntity):
    _attr_translation_key = "firmware"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.CONFIG
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS

    def __init__(self, appliance: Appliance) -> None:
        super().__init__(appliance, appliance.updates, "firmware")

    def _running(self) -> dict[str, Any] | None:
        return next((item for item in self.coordinator.data.components if item.get("running")), None)

    @property
    def installed_version(self) -> str | None:
        return self.coordinator.data.installed

    @property
    def latest_version(self) -> str | None:
        """Das Gerät nennt die neue Fassung nicht, nur dass es eine gibt. Der Text hängt darum an der installierten: so endet "Überspringen" mit der nächsten."""
        data = self.coordinator.data
        return f"{data.installed} + {' + '.join(data.pending)}" if data.pending and data.installed else data.installed

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        return latest_version != installed_version

    @property
    def in_progress(self) -> bool:
        return self._running() is not None

    @property
    def update_percentage(self) -> int | None:
        """Laden ist die erste Hälfte, Installieren die zweite."""
        progress = (self._running() or {}).get("progress")
        if not isinstance(progress, dict):
            return None
        try:
            percentage = int(progress.get("download") or 0) // 2 + int(progress.get("installation") or 0) // 2
        except TypeError, ValueError, OverflowError:
            return None
        return percentage if 0 <= percentage <= 100 else None

    @action
    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        if pending := self.coordinator.data.pending:
            await self.appliance.client.install(pending[0])
            self.coordinator.async_touch()
            await self.coordinator.async_refresh()

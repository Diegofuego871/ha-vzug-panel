"""V-ZUG Panel: grafisches Panel für V-ZUG-Geräte in Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import settings, tracker, websocket_api
from .const import DATA_MANAGER, DOMAIN
from .manager import Manager
from .panel import async_register_panel, async_remove_panel
from .sounds import SoundView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    websocket_api.async_register(hass)
    hass.http.register_view(SoundView())
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    manager = Manager(hass)
    await manager.async_start()
    hass.data[DATA_MANAGER] = manager
    await async_register_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    async_remove_panel(hass)
    manager: Manager = hass.data.pop(DATA_MANAGER)
    await manager.async_stop()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await settings.async_remove(hass)
    await tracker.async_remove(hass)

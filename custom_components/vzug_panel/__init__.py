"""V-ZUG Panel: V-ZUG-Geräte in Home Assistant, mit eigenem Panel, Meldungen und Routinen."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import log, memory, routines, settings, tracker, websocket_api
from .api import Client
from .const import CONF_BASE_URL, DATA_LEFT, DATA_LOCK, DATA_MANAGER, DOMAIN, OLD_DOMAIN
from .coordinator import Appliance, VZugConfigEntry
from .devices import async_appliance_entries
from .manager import Manager
from .panel import async_register_panel, async_remove_panel
from .sounds import SoundView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER, Platform.SELECT, Platform.SENSOR, Platform.SWITCH, Platform.UPDATE]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    hass.data[DATA_LOCK] = asyncio.Lock()
    # Einträge, die schon entladen sind, auch wenn Home Assistant sie noch als "wird entladen" führt
    hass.data[DATA_LEFT] = set()
    websocket_api.async_register(hass)
    hass.http.register_view(SoundView())
    return True


async def _async_manager(hass: HomeAssistant) -> Manager:
    """Ein Verwalter und ein Panel für alle Geräte; mehrere Einträge starten gleichzeitig."""
    async with hass.data[DATA_LOCK]:
        if DATA_MANAGER not in hass.data:
            manager = Manager(hass, str((await async_get_integration(hass, DOMAIN)).version))
            await manager.async_start()
            hass.data[DATA_MANAGER] = manager
            await async_register_panel(hass)
        return hass.data[DATA_MANAGER]


async def _async_stop_manager(hass: HomeAssistant, leaving: ConfigEntry) -> None:
    """Mit dem letzten aktiven Eintrag gehen auch Verwalter und Panel."""
    async with hass.data[DATA_LOCK]:
        left: set[str] = hass.data[DATA_LEFT]
        left.add(leaving.entry_id)
        others = [entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.entry_id not in left and entry.state is not ConfigEntryState.NOT_LOADED]
        manager: Manager | None = hass.data.get(DATA_MANAGER)
        if manager is None:
            return
        if others:
            manager.tracker.async_rebuild()
            return
        async_remove_panel(hass)
        del hass.data[DATA_MANAGER]
        await manager.async_stop()


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry) -> bool:
    hass.data[DATA_LEFT].discard(entry.entry_id)
    # Zuerst das Panel: es soll auch da sein, wenn ein Gerät gerade nicht erreichbar ist
    manager = await _async_manager(hass)
    if CONF_BASE_URL not in entry.data:
        # Eintrag aus 0.2 ohne Gerät: er hält nur das Panel offen, bis das erste Gerät hinzugefügt ist
        _drop_old_entry(hass)
        return True

    client = Client(entry.data[CONF_BASE_URL], entry.data.get(CONF_USERNAME), entry.data.get(CONF_PASSWORD))
    entry.async_on_unload(client.aclose)
    appliance = Appliance(hass, entry, client, manager.memory)
    try:
        await appliance.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        # Am Wandschalter aus: mit den letzten Werten einrichten, die Abfrage sieht weiter nach
        if not appliance.recall():
            raise
    entry.runtime_data = appliance
    await _async_register_device(hass, entry, appliance, manager)
    manager.tracker.async_rebuild()
    entry.async_on_unload(appliance.async_add_listener(lambda: manager.tracker.async_evaluate(appliance.device_id)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if appliance.last_update_success:
        appliance.async_keep()
        entry.async_create_background_task(hass, appliance.async_load_rest(), f"{DOMAIN} options")
    _drop_old_entry(hass)
    return True


def _drop_old_entry(hass: HomeAssistant) -> None:
    async def remove() -> None:
        for old in hass.config_entries.async_entries(DOMAIN):
            if CONF_BASE_URL not in old.data and hass.config_entries.async_get_entry(old.entry_id):
                await hass.config_entries.async_remove(old.entry_id)

    if async_appliance_entries(hass):
        # Erst nach der laufenden Einrichtung: der Eintrag kann sich nicht selbst entfernen
        hass.async_create_task(remove(), eager_start=False)


async def _async_register_device(hass: HomeAssistant, entry: ConfigEntry, appliance: Appliance, manager: Manager) -> None:
    registry, meta = dr.async_get(hass), appliance.meta
    assert meta
    mac = dr.format_mac(meta.mac)
    connections = {(dr.CONNECTION_NETWORK_MAC, mac)}
    known = bool(registry.async_get_devices(identifiers={(DOMAIN, mac)}))
    device = registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, mac)}, connections=connections, manufacturer="V-ZUG", name=meta.name or meta.model or "V-ZUG",
        model=meta.model or None, sw_version=appliance.version,
    )
    appliance.device_id = device.id
    if known:
        return
    # Bis 0.2 gehörte dasselbe Gerät zu einer anderen Integration: Einstellungen, Routinen, Name und Raum weiterführen
    for old in registry.async_get_devices(connections=connections):
        source = hass.config_entries.async_get_entry(old.config_entry_id)
        if source and source.domain == OLD_DOMAIN:
            registry.async_update_device(device.id, area_id=old.area_id, name_by_user=old.name_by_user)
            await manager.settings.async_take_over(old.id, device.id)


async def async_unload_entry(hass: HomeAssistant, entry: VZugConfigEntry) -> bool:
    if CONF_BASE_URL in entry.data and not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    if CONF_BASE_URL in entry.data:
        entry.runtime_data.async_keep()
    await _async_stop_manager(hass, entry)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if hass.config_entries.async_entries(DOMAIN):
        return
    # Ein nie erreichbares Gerät wurde nicht entladen: der Verwalter läuft dann noch
    if DATA_LOCK in hass.data:
        await _async_stop_manager(hass, entry)
    await settings.async_remove(hass)
    await tracker.async_remove(hass)
    await log.async_remove(hass)
    await memory.async_remove(hass)
    await routines.async_remove(hass)

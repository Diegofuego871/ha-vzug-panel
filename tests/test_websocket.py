"""WebSocket-Befehl vzug_panel/devices."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from pytest_homeassistant.common import MockConfigEntry


async def _devices(hass_ws_client, hass: HomeAssistant, *args) -> dict:
    client = await hass_ws_client(hass, *args)
    await client.send_json_auto_id({"type": "vzug_panel/devices"})
    return await client.receive_json()


async def test_source_missing(hass: HomeAssistant, entry, hass_ws_client) -> None:
    assert (await _devices(hass_ws_client, hass))["result"] == {"source": False, "devices": []}


async def test_devices(hass: HomeAssistant, entry, hass_ws_client) -> None:
    source = MockConfigEntry(domain="vzug", title="Adora")
    other = MockConfigEntry(domain="other", title="Andere")
    source.add_to_hass(hass)
    other.add_to_hass(hass)
    registry = dr.async_get(hass)
    washer = registry.async_get_or_create(config_entry_id=source.entry_id, identifiers={("vzug", "1")}, name="Waschmaschine", model="AdoraWash V6000", sw_version="1.2")
    dryer = registry.async_get_or_create(config_entry_id=source.entry_id, identifiers={("vzug", "2")}, name="Gerät 2", model="AdoraDry V6000")
    registry.async_get_or_create(config_entry_id=source.entry_id, identifiers={("vzug", "3")}, name="Aus", disabled_by=dr.DeviceEntryDisabler.USER)
    registry.async_get_or_create(config_entry_id=other.entry_id, identifiers={("other", "1")}, name="Lampe")
    registry.async_update_device(washer.id, area_id=ar.async_get(hass).async_create("Waschküche").id)
    registry.async_update_device(dryer.id, name_by_user="Tumbler")

    result = (await _devices(hass_ws_client, hass))["result"]
    assert result["source"] is True
    assert result["devices"] == [
        {"id": dryer.id, "name": "Tumbler", "model": "AdoraDry V6000", "sw_version": None, "area": None},
        {"id": washer.id, "name": "Waschmaschine", "model": "AdoraWash V6000", "sw_version": "1.2", "area": "Waschküche"},
    ]

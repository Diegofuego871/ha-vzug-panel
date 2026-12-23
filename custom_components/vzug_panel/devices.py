"""Liest die V-ZUG-Geräte aus den Registries. Einzige Stelle, die die Quell-Integration kennt."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr

from .const import SOURCE_DOMAIN


@callback
def async_devices(hass: HomeAssistant) -> dict[str, Any]:
    """`source`: ist die Quell-Integration eingerichtet? Das Panel unterscheidet damit "fehlt" von "hat keine Geräte"."""
    entries = hass.config_entries.async_entries(SOURCE_DOMAIN)
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)
    found: dict[str, dict[str, Any]] = {}
    for entry in entries:
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if device.disabled_by is not None:
                continue
            area = areas.async_get_area(device.area_id) if device.area_id else None
            found[device.id] = {
                "id": device.id,
                "name": device.name_by_user or device.name,
                "model": device.model,
                "sw_version": device.sw_version,
                "area": area.name if area else None,
            }
    return {
        "source": bool(entries),
        "devices": sorted(found.values(), key=lambda item: (item["name"] or "").casefold()),
    }

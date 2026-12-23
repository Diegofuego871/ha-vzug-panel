"""Liest die V-ZUG-Geräte und ihre Entitäten aus den Registries. Einzige Stelle, die die Quell-Integration kennt."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .const import SOURCE_DOMAIN

# Endung der eindeutigen Kennung in hass-vzug ("<Präfix>-<Endung>") -> unser Name. Bezeichnungen und Entitäts-IDs kann der Nutzer ändern, sie nicht.
SUFFIXES = {
    "sensor-program": "program",
    "sensor-program_end": "end",
    "sensor-status": "status",
    "sensor-last_notification": "note",
    "program-main-program_state": "state",
}


@dataclass(slots=True)
class Machine:
    """Ein Gerät mit den Entitäten, die für einen Lauf zählen."""

    id: str
    name: str
    model: str | None
    sw_version: str | None
    area: str | None
    kind: str
    entities: dict[str, str] = field(default_factory=dict)


def guess_kind(model: str | None, name: str | None) -> str:
    """Art aus Modell und Name. Der Nutzer kann sie in den Einstellungen übersteuern."""
    text = f"{model or ''} {name or ''}".casefold()
    for kind, words in (
        ("dry", ("dry", "tslq", "tumbler", "trockner")),
        ("dish", ("dish", "geschirr")),
        ("wash", ("wash", "slq", "waschm")),
    ):
        if any(word in text for word in words):
            return kind
    return "other"


@callback
def source_ready(hass: HomeAssistant) -> bool:
    return bool(hass.config_entries.async_entries(SOURCE_DOMAIN))


@callback
def async_machines(hass: HomeAssistant) -> dict[str, Machine]:
    devices, entities, areas = dr.async_get(hass), er.async_get(hass), ar.async_get(hass)
    found: dict[str, Machine] = {}
    for entry in hass.config_entries.async_entries(SOURCE_DOMAIN):
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if device.disabled_by is not None:
                continue
            area = areas.async_get_area(device.area_id) if device.area_id else None
            name = device.name_by_user or device.name or device.model or "V-ZUG"
            machine = Machine(device.id, name, device.model, device.sw_version, area.name if area else None, guess_kind(device.model, name))
            for entity in er.async_entries_for_device(entities, device.id):
                if entity.platform != SOURCE_DOMAIN:
                    continue
                for suffix, key in SUFFIXES.items():
                    if entity.unique_id.endswith(f"-{suffix}"):
                        machine.entities[key] = entity.entity_id
            found[device.id] = machine
    return dict(sorted(found.items(), key=lambda item: item[1].name.casefold()))


def as_dict(machine: Machine) -> dict[str, Any]:
    return {"id": machine.id, "name": machine.name, "model": machine.model, "sw_version": machine.sw_version, "area": machine.area}

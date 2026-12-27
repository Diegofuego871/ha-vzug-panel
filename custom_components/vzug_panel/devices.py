"""Die eingerichteten V-ZUG-Geräte und ihre letzten Werte."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr

from .const import CONF_BASE_URL, DOMAIN
from .coordinator import Appliance, Readings


@dataclass(slots=True)
class Machine:
    """Ein Gerät, wie es das Panel zeigt."""

    id: str
    name: str
    model: str | None
    sw_version: str | None
    area: str | None
    area_id: str | None
    kind: str
    entry: ConfigEntry

    @property
    def contact(self) -> datetime | None:
        """Letzte Antwort des Geräts."""
        appliance: Appliance | None = getattr(self.entry, "runtime_data", None)
        return appliance.contact if appliance else None

    @property
    def woken(self) -> datetime | None:
        """Wann zuletzt jemand das schlafende Gerät geweckt hat."""
        appliance: Appliance | None = getattr(self.entry, "runtime_data", None)
        return appliance.woken if appliance else None

    @property
    def readings(self) -> Readings | None:
        """Die letzten Werte; None, solange das Gerät nicht erreichbar ist."""
        # Nach dem Entladen bleibt `runtime_data` sonst mit alten Werten stehen
        if self.entry.state not in (ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS):
            return None
        appliance: Appliance | None = getattr(self.entry, "runtime_data", None)
        return appliance.data if appliance and appliance.last_update_success else None


def guess_kind(model: str | None, name: str | None) -> str:
    """Art aus Modell und Name. Der Nutzer kann sie in den Einstellungen übersteuern."""
    # Das Leerzeichen gehört dazu: der CombiSteam MSLQ ist ein Backofen, keine Adora SLQ
    text = f" {model or ''} {name or ''}".casefold()
    for kind, words in (
        ("dry", ("dry", " tslq", "tumbler", "trockner")),
        ("dish", ("dish", "geschirr")),
        ("wash", ("wash", " slq", "waschm")),
    ):
        if any(word in text for word in words):
            return kind
    return "other"


@callback
def async_appliance_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    """Einträge mit einem Gerät. Bis 0.2 gab es nur einen Eintrag ohne Gerät."""
    return [entry for entry in hass.config_entries.async_entries(DOMAIN) if CONF_BASE_URL in entry.data]


@callback
def async_machines(hass: HomeAssistant) -> dict[str, Machine]:
    """In der Reihenfolge der Bereiche von Home Assistant, darin nach Name; Geräte ohne Bereich zuletzt."""
    devices, areas = dr.async_get(hass), ar.async_get(hass)
    order = {area.id: index for index, area in enumerate(areas.async_list_areas())}
    found: dict[str, Machine] = {}
    for entry in async_appliance_entries(hass):
        if entry.disabled_by is not None:
            continue
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if device.disabled_by is not None:
                continue
            area = areas.async_get_area(device.area_id) if device.area_id else None
            name = device.name_by_user or device.name or device.model or "V-ZUG"
            found[device.id] = Machine(device.id, name, device.model, device.sw_version, area.name if area else None, area.id if area else None, guess_kind(device.model, name), entry)
    return dict(sorted(found.items(), key=lambda item: (order.get(item[1].area_id or "", len(order)), item[1].name.casefold())))


def as_dict(machine: Machine) -> dict[str, Any]:
    return {"id": machine.id, "name": machine.name, "model": machine.model, "sw_version": machine.sw_version, "area": machine.area, "area_id": machine.area_id}

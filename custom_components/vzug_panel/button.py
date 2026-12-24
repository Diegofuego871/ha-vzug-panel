"""Knöpfe: Aktionen des Geräts, neu lesen, nach Aktualisierungen suchen, Programm senden und stoppen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import finite
from .const import DATA_MANAGER, DOMAIN
from .coordinator import Appliance, VZugConfigEntry
from .entity import OptionEntity, VZugEntity, action, async_add_options, async_add_when

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class Description(ButtonEntityDescription):
    press: Callable[[Appliance], Awaitable[None]]


async def _refresh(appliance: Appliance) -> None:
    await appliance.async_probe()
    await appliance.options.async_refresh()
    await appliance.updates.async_refresh()


async def _check_update(appliance: Appliance) -> None:
    await appliance.client.check_update()
    appliance.updates.async_touch()
    await appliance.updates.async_refresh()


def _changeable(value: Any) -> bool:
    options = value.get("options") if isinstance(value, dict) else None
    return isinstance(options, list) and True in options and False in options


def _whole(value: Any, default: int) -> int:
    return int(value) if finite(value) and value >= 0 else default


async def _send(appliance: Appliance) -> None:
    """Das gewählte Programm übertragen, wie "An Gerät senden" in der App. Das Gerät startet erst, wenn jemand seine Tür schliesst."""
    await appliance.async_probe()  # am Gerät kann inzwischen etwas anderes gewählt sein
    selected = appliance.data.selected
    if not selected:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="select_program_first")
    values: dict[str, Any] = {"id": selected["id"], **{key: bool(value.get("set")) for key, value in selected.items() if _changeable(value)}}
    limits = selected.get("starttime")
    if appliance.start_delay:
        if not isinstance(limits, dict) or not _whole(limits.get("max"), 1) or not appliance.client.hh_supports(1, 5):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="delay_not_supported")
        step, most = _whole(limits.get("step"), 0) or 1, _whole(limits.get("max"), 86400)
        seconds = min(round(appliance.start_delay * 3600 / step) * step, most)
        if seconds > 0:
            values["starttime"] = max(seconds, _whole(limits.get("min"), 0))
    await appliance.client.set_program(values)
    # Der Aufschub gilt nur für dieses eine Programm
    appliance.start_delay = 0
    await appliance.async_probe()


async def _stop(appliance: Appliance) -> None:
    await appliance.client.stop_program()
    await appliance.async_probe()


async def _start(appliance: Appliance) -> None:
    if not appliance.client.hh_supports(1, 5):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="start_not_supported")
    await appliance.client.set_program({"status": "active"})
    await appliance.async_probe()


async def _unloaded(appliance: Appliance) -> None:
    if manager := appliance.hass.data.get(DATA_MANAGER):
        manager.tracker.async_acknowledge(appliance.device_id)


UNLOADED = Description(key="unloaded", translation_key="unloaded", press=_unloaded)
REFRESH = Description(key="refresh", translation_key="refresh", entity_category=EntityCategory.CONFIG, press=_refresh)
CHECK_UPDATE = Description(key="check-update", translation_key="check_update", entity_category=EntityCategory.CONFIG, press=_check_update)
PROGRAM = (
    Description(key="send-program", translation_key="send_program", press=_send),
    Description(key="stop-program", translation_key="stop_program", press=_stop),
    # Startet ein Gerät, ohne dass jemand danebensteht; die App von V-ZUG bietet das nicht an. Darum ab Werk ausgeschaltet
    Description(key="start-program", translation_key="start_program", entity_registry_enabled_default=False, press=_start),
)


async def async_setup_entry(hass: HomeAssistant, entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    appliance = entry.runtime_data
    async_add_entities([Button(appliance, REFRESH), Unloaded(appliance, UNLOADED)])
    async_add_when(entry, appliance.updates, lambda: bool(appliance.updates.data.status), lambda: async_add_entities([Button(appliance, CHECK_UPDATE)]))
    async_add_when(entry, appliance.options, lambda: bool(appliance.programs), lambda: async_add_entities(Button(appliance, item) for item in PROGRAM))
    async_add_options(entry, async_add_entities, lambda option: option.type == "action", OptionButton)


class Button(VZugEntity[Appliance], ButtonEntity):
    entity_description: Description

    def __init__(self, appliance: Appliance, description: Description) -> None:
        super().__init__(appliance, appliance, description.key)
        self.entity_description = description

    @action
    async def async_press(self) -> None:
        await self.entity_description.press(self.appliance)


class Unloaded(Button):
    """"Ausgeräumt" wie im Panel und in der Meldung, für die Dashboard-Karte. Braucht das Gerät nicht und wirkt nur, wenn es fertig ist."""

    @property
    def available(self) -> bool:
        return DATA_MANAGER in self.hass.data


class OptionButton(OptionEntity, ButtonEntity):
    @action
    async def async_press(self) -> None:
        if self.option:
            await self.appliance.client.run(self.option)
            self.appliance.cleared = True
            await self.coordinator.async_request_refresh()
            await self.appliance.async_probe()  # die Zähler

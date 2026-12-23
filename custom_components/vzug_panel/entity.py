"""
Grundlage der Entitäten eines Geräts.

Portions Copyright (c) 2023 Simon Berger, MIT License, see LICENSE-hass-vzug.txt.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
import functools
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .api import ApiError, AuthFailed, Option, Refused
from .const import DOMAIN
from .coordinator import Appliance, Options, VZugConfigEntry

# Symbol nach dem Befehl des Geräts; das Panel zeigt dieselben. "mdi:leaf" kennzeichnet dort zugleich den Verbrauch
ICONS = (
    (("child", "lock"), "mdi:lock-outline"),
    (("ecom", "eco_mgmt", "consumption", "averagexper"), "mdi:leaf"),
    (("eco",), "mdi:leaf-circle-outline"),
    (("tone", "sound", "silent"), "mdi:volume-high"),
    (("brightness", "illumination"), "mdi:brightness-6"),
    (("licht", "light"), "mdi:lightbulb-outline"),
    (("image",), "mdi:image-outline"),
    (("angle",), "mdi:eye-outline"),
    (("dryness",), "mdi:tumble-dryer"),
    (("reverse", "spinning"), "mdi:sync"),
    (("door",), "mdi:door"),
    (("delay", "start", "time", "duration"), "mdi:clock-outline"),
    (("water", "aqua", "rinse", "optidos", "detergent", "dosage"), "mdi:water-outline"),
    (("language",), "mdi:translate"),
    (("filter",), "mdi:air-filter"),
)


def option_icon(option: Option) -> str:
    key = option.key.rpartition("-")[2].casefold()
    return next((icon for words, icon in ICONS if any(word in key for word in words)), "mdi:tune")


def action[**P, R](func: Callable[P, Coroutine[Any, Any, R]]) -> Callable[P, Coroutine[Any, Any, R]]:
    """Fehler des Geräts als übersetzte Meldung, ohne Adresse und ohne Ausnahmetext."""

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        entity: Any = args[0]
        try:
            return await func(*args, **kwargs)
        except AuthFailed as err:
            entity.appliance.config_entry.async_start_reauth(entity.hass)
            key, cause = "auth_failed", err
        except Refused as err:
            key, cause = "refused", err
        except ApiError as err:
            key, cause = "no_answer", err
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key=key) from cause

    return wrapper


class VZugEntity[CoordinatorT: DataUpdateCoordinator[Any]](CoordinatorEntity[CoordinatorT]):
    """`key` steht in der eindeutigen Kennung und darf sich nie ändern."""

    _attr_has_entity_name = True

    def __init__(self, appliance: Appliance, coordinator: CoordinatorT, key: str) -> None:
        super().__init__(coordinator)
        assert appliance.meta
        mac = dr.format_mac(appliance.meta.mac)
        self.appliance = appliance
        self._attr_unique_id = f"{mac}-{key}"
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, mac)})

    @property
    def available(self) -> bool:
        return self.appliance.last_update_success

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.coordinator is not self.appliance:
            self.async_on_remove(self.appliance.async_add_listener(self.async_write_ha_state))


class OptionEntity(VZugEntity[Options]):
    """Etwas aus den Benutzereinstellungen des Geräts. Der Name kommt vom Gerät."""

    def __init__(self, appliance: Appliance, option: Option) -> None:
        super().__init__(appliance, appliance.options, f"option-{option.key}")
        self.key = option.key
        self._attr_name = option.name
        self._attr_icon = option_icon(option)
        self._attr_entity_category = EntityCategory.CONFIG if option.type == "action" or (option.alterable and option.type != "status") else EntityCategory.DIAGNOSTIC

    @property
    def option(self) -> Option | None:
        return self.coordinator.data.get(self.key)

    @property
    def available(self) -> bool:
        return super().available and self.option is not None

    @action
    async def _write(self, value: str) -> None:
        if self.option:
            await self.coordinator.async_write(self.option, value)


@callback
def async_add_options(
    entry: VZugConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback, wanted: Callable[[Option], bool], factory: Callable[[Appliance, Option], OptionEntity]
) -> None:
    """Entitäten für die passenden Einstellungen, auch für solche, die erst später erscheinen."""
    appliance = entry.runtime_data
    known: set[str] = set()

    @callback
    def add() -> None:
        new = [option for option in appliance.options.data.values() if option.key not in known and wanted(option)]
        known.update(option.key for option in new)
        if new:
            async_add_entities(factory(appliance, option) for option in new)

    add()
    entry.async_on_unload(appliance.options.async_add_listener(add))


@callback
def async_add_when(entry: VZugConfigEntry, coordinator: DataUpdateCoordinator[Any], ready: Callable[[], bool], add: Callable[[], None]) -> None:
    """`add` einmal aufrufen, sobald feststeht, dass das Gerät die Funktion kennt."""
    done = False

    @callback
    def check() -> None:
        nonlocal done
        if not done and ready():
            done = True
            add()

    check()
    entry.async_on_unload(coordinator.async_add_listener(check))

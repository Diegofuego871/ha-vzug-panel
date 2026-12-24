"""
Was von jedem Gerät im Gedächtnis bleibt: genug, um es auch ausgeschaltet einzurichten und seine letzten Zähler zu zeigen.

Abgelegt nach Eintrag, ohne Adresse, Anmeldung, MAC und Seriennummer.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import CONF_BASE_URL, DOMAIN, STORE_DEVICES


class Memory:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_DEVICES)
        self._kept: dict[str, Any] = {}
        self._unsub: CALLBACK_TYPE | None = None

    async def async_start(self) -> None:
        known = {entry.entry_id for entry in self.hass.config_entries.async_entries(DOMAIN)}
        self._kept = {key: value for key, value in (await self._store.async_load() or {}).items() if key in known}
        self._unsub = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._stopping)

    async def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
        # Sofort schreiben: ein verzögerter Termin legte die Datei nach dem Entfernen wieder an
        await self._store.async_save(self._kept)

    def get(self, entry_id: str) -> Any:
        return self._kept.get(entry_id)

    @callback
    def async_keep(self, entry_id: str, data: dict[str, Any]) -> None:
        if self._kept.get(entry_id) != data:
            self._kept[entry_id] = data
            self._store.async_delay_save(lambda: self._kept, 1)

    @callback
    def _stopping(self, _event: Event) -> None:
        """Beim Beenden wird nichts entladen: hier den letzten Stand holen, Home Assistant schreibt ihn noch."""
        self._unsub = None
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if CONF_BASE_URL in entry.data and entry.state is ConfigEntryState.LOADED:
                entry.runtime_data.async_keep()


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_DEVICES).async_remove()

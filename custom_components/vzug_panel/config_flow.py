"""Einrichtung: nur bestätigen, alles Weitere geschieht im Panel."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class VZugPanelConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ein Panel pro Home Assistant ("single_config_entry" im Manifest)."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="V-ZUG Panel", data={})

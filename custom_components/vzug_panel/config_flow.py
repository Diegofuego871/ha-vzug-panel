"""Geräte hinzufügen: im Heimnetz suchen, Adresse von Hand, Anmeldung; später neu anmelden oder die Adresse ändern."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigEntry, ConfigEntryState, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig, TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .api import ApiError, AuthFailed, Client, Meta, parse_url, same_mac
from .const import CONF_BASE_URL, DOMAIN
from .devices import async_appliance_entries
from .discovery import async_discover

MANUAL = "manual"
CONF_DEVICE = "device"


class VZugPanelConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ein Eintrag je Gerät. Ein Eintrag ohne Adresse stammt aus 0.2 (__init__.py)."""

    VERSION = 1

    def __init__(self) -> None:
        self._url: URL | None = None
        self._username: str | None = None
        self._password: str | None = None
        self._meta: Meta | None = None
        self._found: dict[str, str] = {}

    async def _read(self, *, attempts: int = 2) -> str | None:
        """Das Gerät unter `_url` ansprechen. Gibt den Schlüssel des Fehlers zurück, None bei Erfolg."""
        assert self._url
        client = Client(self._url, self._username, self._password)
        try:
            self._meta = await client.meta(attempts=attempts)
        except AuthFailed:
            return "auth_failed"
        except ApiError:
            return "cannot_connect"
        finally:
            await client.aclose()
        return None

    async def _known(self) -> None:
        """Bereits eingerichtet: nur die neue Adresse übernehmen."""
        assert self._meta
        await self.async_set_unique_id(dr.format_mac(self._meta.mac), raise_on_progress=False)
        self._abort_if_unique_id_configured(updates={CONF_BASE_URL: str(self._url)})

    # ----- Hinzufügen -----

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Suchen und auswählen; ohne Fund direkt zur Eingabe von Hand."""
        errors: dict[str, str] = {}
        if user_input is None:
            configured = {URL(entry.data[CONF_BASE_URL]).host for entry in async_appliance_entries(self.hass)}
            hosts = [host for host in await async_discover(self.hass) if host not in configured]
            names = await asyncio.gather(*(self._describe(host) for host in hosts))
            self._found = dict(zip(hosts, names, strict=True))
        elif user_input[CONF_DEVICE] == MANUAL:
            return await self.async_step_manual()
        else:
            self._url = URL(f"http://{user_input[CONF_DEVICE]}")
            result = await self._connect(errors)
            if result:
                return result
        if not self._found:
            return await self.async_step_manual()
        options = [SelectOptionDict(value=host, label=label) for host, label in self._found.items()]
        select = SelectSelector(SelectSelectorConfig(options=[*options, SelectOptionDict(value=MANUAL, label=MANUAL)], translation_key="device"))
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required(CONF_DEVICE, default=next(iter(self._found))): select}), errors=errors)

    async def _describe(self, host: str) -> str:
        client = Client(f"http://{host}")
        try:
            meta = await client.meta(attempts=1)
        except ApiError:
            return host  # etwa mit Passwort geschützt
        finally:
            await client.aclose()
        return f"{meta.name or meta.model or 'V-ZUG'} ({host})"

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._url = parse_url(user_input[CONF_HOST])
            if self._url is None:
                errors[CONF_HOST] = "invalid_host"
            elif result := await self._connect(errors):
                return result
        return self.async_show_form(step_id="manual", data_schema=self._host_schema(user_input), errors=errors)

    async def _connect(self, errors: dict[str, str]) -> ConfigFlowResult | None:
        self._username = self._password = None
        error = await self._read()
        if error == "auth_failed":
            return await self.async_step_auth()
        if error:
            errors["base"] = error
            return None
        return await self._finish()

    async def async_step_auth(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._username, self._password = user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            if error := await self._read():
                errors["base"] = error
            else:
                return await self._finish()
        return self.async_show_form(step_id="auth", data_schema=self._auth_schema(), errors=errors)

    async def _finish(self) -> ConfigFlowResult:
        assert self._meta
        await self._known()
        data = {CONF_BASE_URL: str(self._url)}
        if self._username and self._password:
            data |= {CONF_USERNAME: self._username, CONF_PASSWORD: self._password}
        return self.async_create_entry(title=self._meta.name or self._meta.model or "V-ZUG", data=data)

    # ----- Von Home Assistant im Netz bemerkt -----

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        entry = await self.async_set_unique_id(dr.format_mac(discovery_info.macaddress))
        self._url = URL(f"http://{discovery_info.ip}")
        if entry and CONF_BASE_URL in entry.data:
            # Beim bekannten Gerät ist nur die Adresse neu: https und ein eigener Anschluss bleiben
            known = URL(entry.data[CONF_BASE_URL])
            self._url = known.with_host(discovery_info.ip)
            # Die MAC nennt der fremde Rechner selbst. Solange das Gerät unter der alten Adresse antwortet, ist die Meldung falsch
            if self._url != known and await self._still_there(entry):
                return self.async_abort(reason="already_configured")
            # Ohne Anmeldung nachsehen. Startet das Gerät erst oder verlangt es ein Passwort, gilt die Meldung aus dem Netz
            if self._url != known and await self._read(attempts=1) is None and self._meta and not same_mac(self._meta.mac, discovery_info.macaddress):
                return self.async_abort(reason="wrong_device")
        self._abort_if_unique_id_configured(updates={CONF_BASE_URL: str(self._url)})
        error = await self._read()
        if error == "cannot_connect":
            return self.async_abort(reason=error)
        self.context["title_placeholders"] = {"name": (self._meta and (self._meta.name or self._meta.model)) or "V-ZUG"}
        return await self.async_step_auth() if error else await self.async_step_confirm()

    @staticmethod
    async def _still_there(entry: ConfigEntry) -> bool:
        """Antwortet das Gerät noch unter der gespeicherten Adresse? Es verträgt nur eine Anfrage aufs Mal, darum über die bestehende Verbindung."""
        running = entry.runtime_data.client if entry.state is ConfigEntryState.LOADED else None
        client = running or Client(entry.data[CONF_BASE_URL], entry.data.get(CONF_USERNAME), entry.data.get(CONF_PASSWORD))
        try:
            return same_mac(await client.mac(), entry.unique_id)
        except ApiError:
            return False
        finally:
            if not running:
                await client.aclose()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await self._finish()
        return self.async_show_form(step_id="confirm", description_placeholders=self.context["title_placeholders"])

    # ----- Ändern -----

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        self._url, self._username = URL(entry_data[CONF_BASE_URL]), entry_data.get(CONF_USERNAME)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._username, self._password = user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            if result := await self._update(errors, {CONF_USERNAME: self._username, CONF_PASSWORD: self._password}):
                return result
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=self._auth_schema(), description_placeholders={"name": self._get_reauth_entry().title}, errors=errors
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Neue Adresse. Die Anmeldung bleibt; ein Eintrag aus 0.2 hat nichts zu ändern."""
        entry = self._get_reconfigure_entry()
        if CONF_BASE_URL not in entry.data:
            return self.async_abort(reason="no_device")
        errors: dict[str, str] = {}
        if user_input is not None:
            self._url = parse_url(user_input[CONF_HOST])
            self._username, self._password = entry.data.get(CONF_USERNAME), entry.data.get(CONF_PASSWORD)
            if self._url is None:
                errors[CONF_HOST] = "invalid_host"
            elif result := await self._update(errors, {CONF_BASE_URL: str(self._url)}):
                return result
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._host_schema(user_input or {CONF_HOST: entry.data[CONF_BASE_URL].removeprefix("http://")}),
            description_placeholders={"name": entry.title}, errors=errors,
        )

    async def _update(self, errors: dict[str, str], changes: dict[str, Any]) -> ConfigFlowResult | None:
        if error := await self._read():
            errors["base"] = error
            return None
        assert self._meta and self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE)
        # Unter der Adresse muss dasselbe Gerät antworten
        await self.async_set_unique_id(dr.format_mac(self._meta.mac))
        self._abort_if_unique_id_mismatch(reason="wrong_device")
        entry = self._get_reauth_entry() if self.source == SOURCE_REAUTH else self._get_reconfigure_entry()
        return self.async_update_reload_and_abort(entry, data_updates=changes)

    # ----- Felder -----

    def _host_schema(self, values: dict[str, Any] | None) -> vol.Schema:
        return self.add_suggested_values_to_schema(vol.Schema({vol.Required(CONF_HOST): str}), values)

    def _auth_schema(self) -> vol.Schema:
        return self.add_suggested_values_to_schema(
            vol.Schema(
                {
                    vol.Required(CONF_USERNAME): TextSelector(TextSelectorConfig(autocomplete="username")),
                    vol.Required(CONF_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")),
                }
            ),
            {CONF_USERNAME: self._username},
        )

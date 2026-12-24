"""Gerät hinzufügen: Suche, Adresse, Anmeldung, Fund im Netz, Neuanmeldung, neue Adresse."""

from __future__ import annotations

from typing import Any

import httpx2
import pytest
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, ConfigFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from custom_components.vzug_panel.api import parse_url
from custom_components.vzug_panel.const import DOMAIN

from .common import Appliance


@pytest.fixture
def found(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    hosts: list[str] = []

    async def discover(hass: HomeAssistant) -> list[str]:
        return hosts

    monkeypatch.setattr("custom_components.vzug_panel.config_flow.async_discover", discover)
    return hosts


async def start(hass: HomeAssistant) -> dict[str, Any]:
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


async def fill(hass: HomeAssistant, form: dict[str, Any], **values: str) -> dict[str, Any]:
    result = await hass.config_entries.flow.async_configure(form["flow_id"], values)
    await hass.async_block_till_done()
    return result


def login(device: Appliance) -> dict[str, str]:
    return {"username": f"{device.password}-name", "password": device.password or ""}


async def test_search_and_choose(hass: HomeAssistant, found: list[str]) -> None:
    known, new, locked = Appliance(hass, "Alt"), Appliance(hass, "Tumbler", "AdoraDry", add=False), Appliance(hass, "Geheim", add=False, password="wort")
    found += [known.host, new.host, locked.host]
    form = await start(hass)
    options = form["data_schema"].schema["device"].config["options"]
    # Eingerichtete Geräte fehlen; ein geschütztes zeigt nur seine Adresse
    assert [item["label"] for item in options] == [f"Tumbler ({new.host})", locked.host, "manual"]
    done = await fill(hass, form, device=new.host)
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["title"] == "Tumbler" and done["data"] == {"base_url": f"http://{new.host}"}


async def test_nothing_found_asks_for_the_address(hass: HomeAssistant, found: list[str]) -> None:
    device = Appliance(hass, add=False)
    form = await start(hass)
    assert form["step_id"] == "manual"
    for host, error in (("kein host", {"host": "invalid_host"}), ("xn--", {"host": "invalid_host"}), ("a\0b", {"host": "invalid_host"}), ("192.0.2.999", {"host": "invalid_host"}), ("192.0.2.254", {"base": "cannot_connect"})):
        form = await fill(hass, form, host=host)
        assert form["errors"] == error
    assert (await fill(hass, form, host=f" {device.host} "))["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("answer", ["", "<b>kein MAC</b>!!", "zz:zz:zz:zz:zz:zz", "12 Zeichen!!", "fc:1b:ff:00:00:0１", '"fc:1b:ff:00:00:01"', "fc 1b ff 00 00 0g", "fc 1b ff 00 0001x", "fc  1b ff 00 0001", "fc\\n1b\\nff\\n00\\n00\\n01"])
async def test_without_a_mac_it_is_no_appliance(hass: HomeAssistant, found: list[str], answer: str) -> None:
    device = Appliance(hass, add=False)
    device.answers["ai getMacAddress"] = httpx2.Response(200, text=answer)
    assert (await fill(hass, await start(hass), host=device.host))["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize("answer", ["fc:1b:ff:00:00:01", " FC:1B:FF:00:00:01\n", "FC-1B-FF-00-00-01", "FC1B.FF00.0001", "fc1bff000001"])
async def test_every_spelling_of_the_mac(hass: HomeAssistant, found: list[str], answer: str) -> None:
    device = Appliance(hass, add=False)
    device.answers["ai getMacAddress"] = httpx2.Response(200, text=answer)
    done = await fill(hass, await start(hass), host=device.host)
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["result"].unique_id == "fc:1b:ff:00:00:01"
    assert dr.async_get(hass).async_get_devices(identifiers={(DOMAIN, "fc:1b:ff:00:00:01")})


@pytest.mark.parametrize("answer", ["FC 1B FF 00 00 01", "fc 1b ff 00 00 01", "FC_1B_FF_00_00_01", "fc_1b_ff_00_00_01", "FC.1B.FF.00.00.01", "FC:1B-FF:00:00:01"])
async def test_spelling_home_assistant_does_not_know(hass: HomeAssistant, found: list[str], answer: str) -> None:
    """Home Assistant lässt sie, wie sie ist: die Kennung bestehender Einträge bleibt damit dieselbe, auch nach einem Neustart."""
    device = Appliance(hass, add=False)
    device.answers["ai getMacAddress"] = httpx2.Response(200, text=f" {answer}\n")
    entry = (await fill(hass, await start(hass), host=device.host))["result"]
    assert entry.unique_id == answer and dr.async_get(hass).async_get_devices(identifiers={(DOMAIN, answer)})
    assert await hass.config_entries.async_reload(entry.entry_id) and entry.runtime_data.last_update_success


async def test_password(hass: HomeAssistant, found: list[str]) -> None:
    device = Appliance(hass, add=False, password="wort")
    form = await fill(hass, await start(hass), host=device.host)
    assert form["step_id"] == "auth"
    form = await fill(hass, form, username="falsch", password="falsch")
    assert form["errors"] == {"base": "auth_failed"}
    done = await fill(hass, form, **login(device))
    assert done["type"] is FlowResultType.CREATE_ENTRY and done["data"] == {"base_url": f"http://{device.host}", **login(device)}


async def test_known_appliance_only_gets_its_new_address(hass: HomeAssistant, found: list[str]) -> None:
    device = Appliance(hass)
    hass.config_entries.async_update_entry(device.entry, data={"base_url": "http://192.0.2.254"})
    result = await fill(hass, await start(hass), host=device.host)
    assert result["reason"] == "already_configured" and device.entry.data["base_url"] == f"http://{device.host}"


async def dhcp(hass: HomeAssistant, device: Appliance) -> dict[str, Any]:
    info = DhcpServiceInfo(ip=device.host, hostname="vzug", macaddress=device.mac.replace(":", ""))
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=info)


async def test_found_by_home_assistant(hass: HomeAssistant) -> None:
    device, locked, gone = Appliance(hass, add=False), Appliance(hass, add=False, password="wort"), Appliance(hass, add=False)
    form = await dhcp(hass, device)
    assert form["step_id"] == "confirm" and form["description_placeholders"] == {"name": "Waschmaschine"}
    assert (await fill(hass, form))["type"] is FlowResultType.CREATE_ENTRY
    assert (await dhcp(hass, locked))["step_id"] == "auth"
    gone.reachable = False
    assert (await dhcp(hass, gone))["reason"] == "cannot_connect"
    assert (await dhcp(hass, device))["reason"] == "already_configured"


async def test_confirm_without_the_retired_call(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    """Home Assistant kennt `_set_confirm_only` nur noch als veralteten Leerlauf und kann es jederzeit entfernen."""
    monkeypatch.delattr(ConfigFlow, "_set_confirm_only", raising=False)
    assert (await dhcp(hass, Appliance(hass, add=False)))["step_id"] == "confirm"


async def test_password_changed_later(hass: HomeAssistant) -> None:
    device = Appliance(hass)
    await device.setup()
    device.password = "neu"
    await device.poll()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth" and flow["step_id"] == "reauth_confirm"
    assert (await fill(hass, flow, username="falsch", password="falsch"))["errors"] == {"base": "auth_failed"}
    assert (await fill(hass, flow, **login(device)))["reason"] == "reauth_successful"
    assert device.appliance.last_update_success


async def test_new_address(hass: HomeAssistant) -> None:
    device, other = Appliance(hass), Appliance(hass, "Tumbler", add=False)
    await device.setup()
    result = await fill(hass, await device.entry.start_reconfigure_flow(hass), host=other.host)
    assert result["reason"] == "wrong_device" and device.entry.data["base_url"] == f"http://{device.host}"
    result = await fill(hass, await device.entry.start_reconfigure_flow(hass), host=f"http://{device.host}/")
    assert result["reason"] == "reconfigure_successful" and device.entry.data["base_url"] == f"http://{device.host}"


def test_parse_url() -> None:
    good = {"192.0.2.1": "http://192.0.2.1", "https://geraet.local/ui?x=1": "https://geraet.local", "http://192.0.2.1:8080": "http://192.0.2.1:8080"}
    assert {text: str(parse_url(text)) for text in good} == good
    assert [parse_url(text) for text in ("", "a b", "ftp://x", "file:///etc/passwd", "http://name:wort@192.0.2.1", "http://x:99999")] == [None] * 6
    # Auch was erst beim Zerlegen oder beim Verbinden scheiterte
    assert [parse_url(text) for text in ("xn--", "http://xn--a", "a\0b", "a\x07b", "a\x7fb", "192.0.2.999", "][@")] == [None] * 7
    assert str(parse_url("gerät.local")) == "http://xn--gert-noa.local"

"""Ausgeschaltete Geräte: Neustart ohne sie, letzte Werte, Verbindung und wie schnell sie wieder da sind."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import httpx2
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER, DOMAIN, STORE_DEVICES

from .common import Appliance, advance

LOCK = {"UserXsettings": {"ChildproofXlock": {"type": "boolean", "description": "Kindersicherung", "value": "false", "alterable": "true"}}}
NOTE = "Programm 40°C Buntwäsche beendet. Energie: 0,4kWh, Wasser: 102ℓ"
LOCKED = "option-UserXsettings-ChildproofXlock"
KEPT = {"energy": "96.3", "water": "6893.8", "message": NOTE}


@pytest.fixture
async def washer(hass: HomeAssistant, freezer) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    await hass.config.async_update(time_zone="UTC", language="de")
    device = Appliance(hass)
    device.options, device.waits, real = LOCK, [], device.respond
    device.off = False

    def respond(request: httpx2.Request) -> httpx2.Response:
        if device.off:
            device.waits.append(request.extensions["timeout"]["connect"])
            raise httpx2.ConnectTimeout("no answer", request=request)
        return real(request)

    device.respond = respond
    await device.setup()
    await hass.async_block_till_done(wait_background_tasks=True)
    await device.set(last_notification=(NOTE, dt_util.utcnow()))
    return device


def state(hass: HomeAssistant, device: Appliance, domain: str, key: str) -> State:
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{device.mac}-{key}")
    found = entity_id and hass.states.get(entity_id)
    assert found, (key, sorted(hass.states.async_entity_ids()))
    return found


def counters(hass: HomeAssistant, device: Appliance) -> dict[str, str]:
    return {key: state(hass, device, "sensor", key).state for key in KEPT}


def tile(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data[DATA_MANAGER].snapshot()["devices"][0]


async def restart(hass: HomeAssistant, device: Appliance, freezer, *, off: bool) -> None:
    assert await hass.config_entries.async_unload(device.entry.entry_id)
    freezer.tick(3600)
    device.off = off
    await hass.config_entries.async_setup(device.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_switched_off_while_running(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Was das Gerät zuletzt gezählt hat, stimmt weiterhin; bedienen lässt es sich nicht."""
    assert state(hass, washer, "binary_sensor", "connection").state == "on" and tile(hass)["contact"] is None
    seen = dt_util.utcnow()
    washer.off = True
    await advance(hass, freezer, 600)
    assert counters(hass, washer) == KEPT
    connection = state(hass, washer, "binary_sensor", "connection")
    assert connection.state == "off" and seen <= dt_util.parse_datetime(connection.attributes["last_contact"]) <= seen + timedelta(minutes=2)
    assert tile(hass)["contact"] == connection.attributes["last_contact"] and not tile(hass)["reachable"]
    assert state(hass, washer, "switch", LOCKED).state == state(hass, washer, "sensor", "zh_mode").state == "unavailable"


async def test_restart_without_the_appliance(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    before = tile(hass)
    await restart(hass, washer, freezer, off=True)
    assert washer.entry.state is ConfigEntryState.LOADED
    assert counters(hass, washer) == KEPT
    assert state(hass, washer, "sensor", "card").state == "idle" and state(hass, washer, "binary_sensor", "connection").state == "off"
    after = tile(hass)
    assert after["contact"].startswith("2026-12-23T08:0") and {k: after[k] for k in ("id", "name", "model", "kind", "last_program")} == {k: before[k] for k in ("id", "name", "model", "kind", "last_program")}


@pytest.mark.parametrize("by_hand", [False, True])
async def test_back_asleep_reads_the_options_once(hass: HomeAssistant, washer: Appliance, freezer, by_hand: bool) -> None:
    """Lief beim Ausschalten, schläft bei der Rückkehr: beides war ein Grund, die Einstellungen zu lesen, rund 20 Anfragen je Mal."""
    await washer.run(600)
    await hass.async_block_till_done(wait_background_tasks=True)
    washer.off = True
    await advance(hass, freezer, 600)
    washer.program, washer.end, washer.off = "standby", None, False
    washer.options = {"UserXsettings": {"ChildproofXlock": {**LOCK["UserXsettings"]["ChildproofXlock"], "value": "true"}}}
    washer.calls.clear()
    if by_hand:
        await washer.appliance.async_probe()
    await advance(hass, freezer, 180)
    assert state(hass, washer, "switch", LOCKED).state == "on" and washer.calls.count("hh getCategories") == 1


@pytest.mark.parametrize("answer", ["", "<html>busy</html>", "FC:1B", "12345678901234567"])
async def test_restart_with_an_unusable_mac(hass: HomeAssistant, washer: Appliance, freezer, answer: str) -> None:
    """Eine einzige unbrauchbare Antwort legte ein zweites Gerät samt neuen Entitäten an, und das blieb."""

    def known() -> tuple[set[str], set[str]]:
        entry_id = washer.entry.entry_id
        return ({item.id for item in dr.async_entries_for_config_entry(dr.async_get(hass), entry_id)}, {item.unique_id for item in er.async_entries_for_config_entry(er.async_get(hass), entry_id)})

    before = known()
    washer.answers["ai getMacAddress"] = httpx2.Response(200, text=answer)
    await restart(hass, washer, freezer, off=False)
    assert washer.entry.state is ConfigEntryState.LOADED and counters(hass, washer) == KEPT
    washer.answers.clear()
    await advance(hass, freezer, 60)
    assert state(hass, washer, "binary_sensor", "connection").state == "on"
    await restart(hass, washer, freezer, off=False)
    assert known() == before


@pytest.mark.parametrize("answer", ["", "zz:zz:zz:zz:zz:zz"])
async def test_back_with_an_unusable_mac(hass: HomeAssistant, washer: Appliance, freezer, answer: str) -> None:
    washer.off = True
    await advance(hass, freezer, 180)
    washer.off, washer.answers["ai getMacAddress"] = False, httpx2.Response(200, text=answer)
    await advance(hass, freezer, 60)
    assert washer.appliance.meta.mac.lower() == washer.mac
    washer.answers.clear()
    await advance(hass, freezer, 60)
    assert state(hass, washer, "binary_sensor", "connection").state == "on"


@pytest.mark.parametrize("extra", [{"water": None}, {"water": 5}, {"water": "x"}, {"version": 3}])
async def test_restart_when_a_part_of_the_counters_is_no_object(hass: HomeAssistant, freezer, extra: dict[str, Any]) -> None:
    """Der Teil zählt nicht, der Rest gilt: auch beim Einrichten und im Gedächtnis."""
    device = Appliance(hass)
    device.eco = {"energy": {"total": 5.5}, **extra}
    await device.setup()
    assert state(hass, device, "sensor", "energy").state == "5.5"
    assert await hass.config_entries.async_unload(device.entry.entry_id)
    device.reachable = False
    await hass.config_entries.async_setup(device.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert device.entry.state is ConfigEntryState.LOADED and state(hass, device, "sensor", "energy").state == "5.5"


async def test_back_within_a_minute(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await restart(hass, washer, freezer, off=True)
    await advance(hass, freezer, 26 * 60)
    washer.off = False
    await advance(hass, freezer, 60)
    assert state(hass, washer, "binary_sensor", "connection").state == "on" and tile(hass)["contact"] is None and tile(hass)["reachable"]
    assert "last_contact" not in state(hass, washer, "binary_sensor", "connection").attributes
    assert state(hass, washer, "switch", LOCKED).state == "off"


async def test_only_brief_questions_while_away(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    washer.off = True
    await advance(hass, freezer, 600)
    washer.waits.clear()
    await advance(hass, freezer, 180)
    assert 3 <= len(washer.waits) <= 6 and set(washer.waits) == {3}


async def test_a_run_begun_right_after_switching_on(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await restart(hass, washer, freezer, off=True)
    await advance(hass, freezer, 26 * 60)
    washer.off = False
    washer.program, washer.end = "40°C Buntwäsche", dt_util.utcnow() + timedelta(minutes=60)
    await advance(hass, freezer, 60)
    assert tile(hass)["phase"] == "running" and tile(hass)["program"] == "40°C Buntwäsche"


async def test_password_set_while_away(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await restart(hass, washer, freezer, off=True)
    washer.off, washer.password = False, "wort"
    await advance(hass, freezer, 60)
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"


async def test_last_values_survive_the_stop(hass: HomeAssistant, washer: Appliance, freezer, hass_storage) -> None:
    """Beim Beenden von Home Assistant wird nichts entladen: was seit dem letzten Speichern kam, muss trotzdem in die Datei."""
    washer.eco["energy"]["total"] = 97.1
    await washer.poll()
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await advance(hass, freezer, 10)
    kept = hass_storage[STORE_DEVICES]["data"][washer.entry.entry_id]
    assert kept["eco"]["energy"]["total"] == 97.1
    assert washer.mac not in str(kept).lower() and washer.host not in str(kept) and "222222" not in str(kept)


@pytest.mark.parametrize("damage", ["kaputt", {"kind": 5}, {}, None])
async def test_damaged_store(hass: HomeAssistant, washer: Appliance, freezer, hass_storage, damage: Any) -> None:
    """Ohne brauchbares Gedächtnis gilt, was für ein neues Gerät gilt: Home Assistant versucht es später erneut."""
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    hass_storage[STORE_DEVICES]["data"] = {washer.entry.entry_id: damage}
    washer.off = True
    await hass.config_entries.async_setup(washer.entry.entry_id)
    assert washer.entry.state is ConfigEntryState.SETUP_RETRY
    hass.config_entries.async_get_entry(washer.entry.entry_id).async_cancel_retry_setup()
    await hass.config_entries.async_remove(washer.entry.entry_id)
    assert STORE_DEVICES not in hass_storage


async def test_switching_off_is_no_error_in_the_log(hass: HomeAssistant, washer: Appliance, freezer, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO")
    caplog.clear()
    washer.off = True
    await advance(hass, freezer, 600)
    found = [record for record in caplog.records if record.name.startswith("custom_components.vzug_panel")]
    assert [record.levelname for record in found if "appliance" in record.getMessage()] == ["INFO"]
    assert not [record.getMessage() for record in found if record.levelname in ("WARNING", "ERROR")]


async def test_broken_answers_stay_an_error_in_the_log(hass: HomeAssistant, washer: Appliance, freezer, caplog: pytest.LogCaptureFixture) -> None:
    caplog.clear()
    washer.answers["ai getLastPUSHNotifications"] = httpx2.Response(500)
    await advance(hass, freezer, 600)
    assert [record.levelname for record in caplog.records if "Error fetching vzug_panel appliance" in record.getMessage()] == ["ERROR"]

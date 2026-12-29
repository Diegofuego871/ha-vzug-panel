"""Einstellungen, Programme und Software des Geräts als Entitäten von Home Assistant."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import httpx2
import pytest
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant.common import async_capture_events

from .common import Appliance, advance


def command(kind: str, name: str, value: str, **more: Any) -> dict[str, Any]:
    return {"type": kind, "description": name, "value": value, **more}


def options() -> dict[str, dict[str, dict[str, Any]]]:
    return {
        "UserXsettings": {
            "ChildproofXlock": command("boolean", "Kindersicherung", "false"),
            "Brightness": command("range", "Helligkeit", "3", minMax=["1", "4"]),
            "ViewingXangle": command("selection", "Blickwinkel", "von oben", options=["von oben", "von unten"]),
            "FILTER_STATE": command("range", "Filter", "2", minMax=["0", "9"], alterable=False),
            "HOT_WATER": command("boolean", "Warmwasser", "true", alterable=False),
        },
        "EcoManagement": {
            "TotalXconsumption": command("status", "Gesamtverbrauch", " \ue012 4 kWh,  0ℓ "),
            "TotalXconsumptionDEL": command("action", "", "Löschen"),
            "RESET_FILTER": command("action", "", ""),
        },
    }


@pytest.fixture
async def dryer(hass: HomeAssistant) -> Appliance:
    device = Appliance(hass, "Tumbler", "AdoraDry V4000")
    device.kind, device.options, device.api = "", options(), "1.8.0"
    await start(device)
    return device


async def start(device: Appliance) -> None:
    await device.setup()
    await device.hass.async_block_till_done(wait_background_tasks=True)


async def call(hass: HomeAssistant, entity_id: str, service: str, **data: Any) -> None:
    await hass.services.async_call(entity_id.partition(".")[0], service, {"entity_id": entity_id, **data}, blocking=True)


def value(hass: HomeAssistant, entity_id: str) -> str | None:
    state = hass.states.get(entity_id)
    return state.state if state else None


async def test_every_option_is_an_entity(hass: HomeAssistant, dryer: Appliance) -> None:
    states = {
        "switch.tumbler_kindersicherung": "off", "number.tumbler_helligkeit": "3.0", "select.tumbler_blickwinkel": "von oben",
        "sensor.tumbler_filter": "2", "binary_sensor.tumbler_warmwasser": "on", "sensor.tumbler_gesamtverbrauch": "4 kWh, 0ℓ",
        "button.tumbler_gesamtverbrauch_loschen": "unknown", "button.tumbler_reset_filter": "unknown",
        "binary_sensor.tumbler_error": "off", "sensor.tumbler_v_zug_home": "operate", "sensor.tumbler_cloud_connection": "connected",
        "update.tumbler_software": "off", "button.tumbler_refresh_now": "unknown", "button.tumbler_check_for_updates": "unknown",
    }
    assert {key: value(hass, key) for key in states} == states
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, dryer.entry.entry_id)
    assert {item.device_id for item in entries} == {dryer.id}
    assert registry.async_get("switch.tumbler_kindersicherung").entity_category is EntityCategory.CONFIG
    assert registry.async_get("sensor.tumbler_filter").entity_category is EntityCategory.DIAGNOSTIC
    assert (hass.states.get("number.tumbler_helligkeit").attributes["min"], hass.states.get("number.tumbler_helligkeit").attributes["max"]) == (1, 4)
    assert not [item for item in entries if "11111" in item.unique_id]


@pytest.mark.parametrize(
    ("entity_id", "service", "data", "write", "after"),
    [
        ("switch.tumbler_kindersicherung", "turn_on", {}, ("setChildproofXlock", "true"), "on"),
        ("number.tumbler_helligkeit", "set_value", {"value": 4}, ("setBrightness", "4"), "4.0"),
        ("select.tumbler_blickwinkel", "select_option", {"option": "von unten"}, ("setViewingXangle", "von unten"), "von unten"),
    ],
)
async def test_change(hass: HomeAssistant, dryer: Appliance, entity_id: str, service: str, data: dict[str, Any], write: tuple[str, str], after: str) -> None:
    await call(hass, entity_id, service, **data)
    assert dryer.writes == [write] and value(hass, entity_id) == after


async def test_action(hass: HomeAssistant, dryer: Appliance) -> None:
    dryer.eco = {"energy": {"total": 0}}
    await call(hass, "button.tumbler_gesamtverbrauch_loschen", "press")
    # Nach dem Löschen gilt der alte Stand nicht weiter
    assert dryer.writes == [("doTotalXconsumptionDEL", None)] and value(hass, "sensor.tumbler_energy") == "unknown"


@pytest.mark.parametrize(
    ("answer", "key"),
    [(httpx2.Response(403), "refused"), (httpx2.Response(200, json={"error": {"code": 400.03}}), "refused"), (httpx2.Response(500), "no_answer"), (httpx2.Response(401), "auth_failed")],
)
async def test_refused_change(hass: HomeAssistant, dryer: Appliance, answer: httpx2.Response, key: str) -> None:
    dryer.answers["hh setChildproofXlock"] = answer
    with pytest.raises(HomeAssistantError) as caught:
        await call(hass, "switch.tumbler_kindersicherung", "turn_on")
    assert caught.value.translation_key == key and dryer.host not in str(caught.value)
    assert value(hass, "switch.tumbler_kindersicherung") == "off"
    assert bool(hass.config_entries.flow.async_progress()) is (key == "auth_failed")


async def test_one_refused_command_does_not_hide_the_others(hass: HomeAssistant) -> None:
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.options = {"a": {"Weg": {"error": {"code": 400}}, "Komisch": {"type": "neu"}, "Ohne": {"type": "range", "value": "1"}, "Ton": command("boolean", "Tastenton", "true")}}
    await start(device)
    assert value(hass, "switch.tumbler_tastenton") == "on"
    assert [item for item in device.appliance.options.data] == ["a-Ton"]


@pytest.mark.parametrize(("given", "state"), [(5, None), (True, None), (["a"], "a"), ({"a": 1}, "a")])
async def test_unusable_choices_do_not_hide_the_others(hass: HomeAssistant, given: Any, state: str | None) -> None:
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.options = {"a": {"Wahl": command("selection", "Wahl", "a", options=given), "Ton": command("boolean", "Tastenton", "true")}}
    await start(device)
    assert value(hass, "switch.tumbler_tastenton") == "on" and value(hass, "select.tumbler_wahl") == state


@pytest.mark.parametrize("given", ["abc", 5, [1]])
async def test_unusable_detergents_do_not_hide_the_others(hass: HomeAssistant, given: Any) -> None:
    device = Appliance(hass)
    device.api, device.options = "1.12.0", {"a": {"Ton": command("boolean", "Tastenton", "true")}}
    device.answers["hh getUserSettings"] = httpx2.Response(200, json={"value": given})
    await start(device)
    assert value(hass, "switch.waschmaschine_tastenton") == "on" and value(hass, "select.waschmaschine_optidos_a") is None


async def test_options_survive_a_busy_appliance(hass: HomeAssistant, dryer: Appliance) -> None:
    dryer.answers["hh getCategories"] = httpx2.Response(200, json=[])
    options = dryer.appliance.options
    for _ in range(2):
        await options.async_refresh()
        assert options.last_update_success and value(hass, "switch.tumbler_kindersicherung") == "off"
    del dryer.answers["hh getCategories"]
    # Später dazugekommen, etwa nach einer Aktualisierung
    dryer.options["UserXsettings"]["Neu"] = command("boolean", "Neu", "true")
    await options.async_refresh()
    await hass.async_block_till_done()
    assert value(hass, "switch.tumbler_neu") == "on"


async def test_options_are_read_again_when_a_program_ends(hass: HomeAssistant, dryer: Appliance, freezer) -> None:
    await dryer.run()
    await hass.async_block_till_done(wait_background_tasks=True)
    dryer.options["UserXsettings"]["ChildproofXlock"]["value"] = "true"
    await dryer.standby()
    await advance(hass, freezer, 15)
    assert value(hass, "switch.tumbler_kindersicherung") == "on"


async def test_errors_only_when_displayed(hass: HomeAssistant, dryer: Appliance) -> None:
    """Interne Fehler, die das Gerät nicht anzeigt, zählen nicht."""
    assert value(hass, "binary_sensor.tumbler_error") == "off"
    dryer.errors = ["F12"]
    await dryer.poll()
    assert value(hass, "binary_sensor.tumbler_error") == "on" and hass.states.get("binary_sensor.tumbler_error").attributes["codes"] == ["F12"]


async def test_unreachable(hass: HomeAssistant, dryer: Appliance) -> None:
    dryer.reachable = False
    await dryer.poll(3)
    for entity_id in ("switch.tumbler_kindersicherung", "update.tumbler_software", "button.tumbler_refresh_now", "sensor.tumbler_gesamtverbrauch"):
        assert value(hass, entity_id) == "unavailable"


@pytest.mark.parametrize("api", ["1.8.0", "1.12.0"])
async def test_optidos(hass: HomeAssistant, api: str) -> None:
    device = Appliance(hass)
    device.api = api
    hidden = {"detergentAneutral": {"value": "Colour detergent"}, "dosageA": {"value": "60", "minMax": ["20", "100"]}}
    real = device.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        asked = request.url.params.get("value") or ""
        if request.url.params["command"] == "getCommand" and asked in hidden:
            return httpx2.Response(200, json=hidden[asked])
        if request.url.params["command"] == "getUserSettings" and asked.endswith('_A"}'):
            return httpx2.Response(200, json={"value": {"set": "COLOR"} if "DETERGENT" in asked else {"set": 60, "min": 20, "max": 100}})
        return real(request)

    device.respond = respond  # type: ignore[method-assign]
    await start(device)
    assert value(hass, "select.waschmaschine_optidos_a") == "Colour detergent" and value(hass, "number.waschmaschine_optidos_a_ml") == "60.0"
    await call(hass, "select.waschmaschine_optidos_a", "select_option", option="No detergent")
    assert device.writes == [("setdetergentAneutral", "No detergent")] and value(hass, "select.waschmaschine_optidos_a") == "No detergent"


HUGE = "1" + "0" * 400


@pytest.mark.parametrize("limit", [HUGE, f"-{HUGE}", "1e999", '"nan"', '"inf"'])
async def test_impossible_limits_do_not_hide_the_others(hass: HomeAssistant, limit: str) -> None:
    device = Appliance(hass, "Tumbler", "AdoraDry V4000")
    device.options, real = options(), device.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        if request.url.params["command"] == "getCommand" and request.url.params["value"] == "Brightness":
            return httpx2.Response(200, text=f'{{"type":"range","description":"Helligkeit","value":"3","minMax":[1,{limit}]}}')
        return real(request)

    device.respond = respond  # type: ignore[method-assign]
    await start(device)
    assert value(hass, "switch.tumbler_kindersicherung") == "off" and value(hass, "number.tumbler_helligkeit") is None


@pytest.mark.parametrize("limit", [HUGE, "1e999", '"nan"'])
async def test_impossible_dosage_does_not_hide_the_others(hass: HomeAssistant, limit: str) -> None:
    device = Appliance(hass)
    device.api, device.options = "1.12.0", options()
    device.answers["hh getUserSettings"] = httpx2.Response(200, text=f'{{"value":{{"set":60,"min":20,"max":{limit}}}}}')
    await start(device)
    assert value(hass, "switch.waschmaschine_kindersicherung") == "off" and value(hass, "number.waschmaschine_optidos_a_ml") is None


# ----- Programme -----


@pytest.fixture
async def dish(hass: HomeAssistant) -> Appliance:
    device = Appliance(hass, "Spüler", "AdoraDish V6000")
    device.kind, device.api = "GS", "1.8.0"
    delay = {"min": 0, "max": 86400, "step": 600}
    device.programs = {50: {"id": 50, "name": "Eco", "status": "idle", "starttime": delay, "partialload": {"set": True, "options": [True, False]}, "dryPlus": {"set": False}}, 51: {"id": 51, "name": "Automatik"}}
    await start(device)
    await device.set(program="active")
    return device


async def test_nothing_starts_an_appliance_from_afar(hass: HomeAssistant, dish: Appliance) -> None:
    """Der Startknopf bis 1.0.10 ist weg, auch sein Eintrag in der Registry. Ein fremder mit derselben Kennung bleibt."""
    registry = er.async_get(hass)
    unique = registry.async_get("button.spuler_stop_programme").unique_id.replace("stop-program", "start-program")
    assert registry.async_get_entity_id("button", "vzug_panel", unique) is None
    registry.async_get_or_create("button", "vzug_panel", unique, config_entry=dish.entry)
    other = registry.async_get_or_create("button", "andere", unique).entity_id
    assert await hass.config_entries.async_reload(dish.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert registry.async_get_entity_id("button", "vzug_panel", unique) is None and registry.async_get(other)


async def test_program(hass: HomeAssistant, dish: Appliance) -> None:
    assert hass.states.get("select.spuler_select_programme").attributes["options"] == ["Eco", "Automatik"]
    assert value(hass, "sensor.spuler_programme_state") == "idle"
    with pytest.raises(HomeAssistantError) as caught:
        await call(hass, "button.spuler_send_to_appliance", "press")
    assert caught.value.translation_key == "select_program_first" and not dish.writes

    await call(hass, "select.spuler_select_programme", "select_option", option="Eco")
    assert value(hass, "select.spuler_select_programme") == "Eco" and value(hass, "binary_sensor.spuler_partial_load") == "on"
    await call(hass, "number.spuler_start_delay", "set_value", value=2)
    await call(hass, "button.spuler_send_to_appliance", "press")
    await call(hass, "button.spuler_stop_programme", "press")
    # Nur Optionen, die das Gerät ändern lässt; ohne Leerzeichen, sonst lehnt es ab
    assert [text for _, text in dish.writes] == ['{"id":50}', '{"id":50,"partialload":true,"starttime":7200}', '{"status":"idle"}']
    assert value(hass, "number.spuler_start_delay") == "0"


async def test_program_chosen_while_asleep(hass: HomeAssistant, dish: Appliance) -> None:
    """Das Gerät meldet sich nach der Wahl noch kurz als schlafend; das gewählte Programm steht trotzdem da."""
    await dish.standby()
    await call(hass, "select.spuler_select_programme", "select_option", option="Automatik")
    assert value(hass, "select.spuler_select_programme") == "Automatik"


@pytest.mark.parametrize(("ids", "names"), [([[1], 50], {50: "Eco"}), ([{"a": 1}, 50], {50: "Eco"}), (["50"], {"50": "Eco"}), ([50.0], {50: "Eco"})])
async def test_unusable_program_ids_do_not_hide_the_others(hass: HomeAssistant, ids: list[Any], names: dict[Any, str]) -> None:
    device = Appliance(hass, "Spüler", "AdoraDish V6000")
    device.kind, real = "GS", device.respond
    answers = {"getAllProgramIds": ids, "getProgram": [{"id": 50, "name": "Eco", "status": "idle"}]}

    def respond(request: httpx2.Request) -> httpx2.Response:
        found = answers.get(request.url.params["command"])
        return httpx2.Response(200, json=found) if found else real(request)

    device.respond = respond  # type: ignore[method-assign]
    await start(device)
    assert device.appliance.options.last_update_success and device.appliance.programs == names


@pytest.mark.parametrize("seconds", ["1e300", "1e999", "1" + "0" * 400])
async def test_impossible_start(hass: HomeAssistant, dish: Appliance, caplog: pytest.LogCaptureFixture, seconds: str) -> None:
    dish.answers["hh getProgram"] = httpx2.Response(200, text=f'[{{"id":50,"status":"timed","starttime":{{"act":{seconds}}}}}]')
    await dish.poll()
    assert value(hass, "sensor.spuler_programme_state") == "timed" and value(hass, "sensor.spuler_programme_start") == "unknown"
    assert "OverflowError" not in caplog.text


@pytest.mark.parametrize(("most", "hours"), [("NaN", 24), ("1e999", 24), (HUGE, 24), (f"-{HUGE}", 24), ('"7200"', 24), ("null", 24), ("true", 1), ("0", 1), ("-5", 1), ("7200", 2), ("9000.0", 2.5)])
async def test_impossible_delay(hass: HomeAssistant, dish: Appliance, caplog: pytest.LogCaptureFixture, most: str, hours: float) -> None:
    """"NaN" ist kein JSON, Python liest es trotzdem. Home Assistant schrieb den Zustand damit endlos neu."""
    dish.answers["hh getProgram"] = httpx2.Response(200, text=f'[{{"id":50,"status":"selected","starttime":{{"act":NaN,"max":{most}}}}}]')
    await dish.poll()
    assert hass.states.get("number.spuler_start_delay").attributes["max"] == hours
    assert "endless loop" not in caplog.text and "OverflowError" not in caplog.text


@pytest.mark.parametrize("running", ["scheduled", "by hand"])
async def test_refresh_wins_over_a_running_one(hass: HomeAssistant, dish: Appliance, monkeypatch: pytest.MonkeyPatch, running: str) -> None:
    """Am schlafenden Gerät gewählt, während eine Abfrage noch auf den Status wartet: die Abfrage von Hand danach muss die Wahl sehen."""
    await dish.standby()
    appliance = dish.appliance
    real, reached, go_on = appliance.client.status, asyncio.Event(), asyncio.Event()

    async def slow() -> dict[str, Any]:
        monkeypatch.setattr(appliance.client, "status", real)
        answer = await real()
        reached.set()
        await go_on.wait()
        return answer

    monkeypatch.setattr(appliance.client, "status", slow)
    if running == "scheduled":
        appliance._probed -= timedelta(minutes=6)
    first = hass.async_create_task(appliance.async_refresh() if running == "scheduled" else appliance.async_probe())
    await reached.wait()
    second = hass.async_create_task(appliance.async_probe())
    await asyncio.sleep(0)
    go_on.set()
    read = appliance.client.program

    async def program() -> dict[str, Any] | None:
        answer = await read()
        dish.selected = {**dish.programs[50], "status": "selected"}
        return answer

    monkeypatch.setattr(appliance.client, "program", program)
    if running == "scheduled":
        dish.selected = {**dish.programs[50], "status": "selected"}
    await first
    await second
    assert appliance.data.selected and appliance._probed


async def test_appliance_with_zones_offers_no_program(hass: HomeAssistant) -> None:
    device = Appliance(hass, "Ofen", "Combair")
    device.kind, device.programs, device.selected = "BO", {1: {"id": 1, "name": "Heissluft"}}, {"id": 1, "zone": "cookingChamber1", "status": "active"}
    await start(device)
    assert value(hass, "select.ofen_select_programme") is None


# ----- Software -----


async def test_update(hass: HomeAssistant, dryer: Appliance) -> None:
    dryer.update |= {"isHHGUpdateAvailable": True}
    await call(hass, "button.tumbler_check_for_updates", "press")
    assert value(hass, "update.tumbler_software") == "on"
    dryer.update |= {"status": "updating", "components": [{"name": "HHG", "running": True, "progress": {"download": 100, "installation": 20}}]}
    await call(hass, "update.tumbler_software", "install")
    assert dryer.writes == [("checkUpdate", None), ("doHHGUpdate", None)]
    state = hass.states.get("update.tumbler_software")
    assert state.attributes["in_progress"] and state.attributes["update_percentage"] == 60

    # Das Gerät startet neu und meldet danach die neue Fassung
    dryer.update = {"status": "idle", "components": []}
    dryer.answers["ai getFWVersion"] = httpx2.Response(200, json={"SW": "1.3.0"})
    await dryer.appliance.updates.async_refresh()
    await hass.async_block_till_done()
    assert value(hass, "update.tumbler_software") == "off" and dr.async_get(hass).async_get(dryer.id).sw_version == "1.3.0"


@pytest.mark.parametrize(("answer", "version", "changes"), [({"SW": "2.0.0"}, "2.0.0", 1), ({}, "1.2.3", 0)])
async def test_new_software_after_an_outage(hass: HomeAssistant, dryer: Appliance, answer: dict[str, str], version: str, changes: int) -> None:
    """Das Wiederverbinden liest die Fassung schon; die Geräteliste muss sie trotzdem bekommen, genau einmal."""
    events = async_capture_events(hass, dr.EVENT_DEVICE_REGISTRY_UPDATED)
    dryer.reachable = False
    await dryer.poll(3)
    dryer.reachable, dryer.answers["ai getFWVersion"] = True, httpx2.Response(200, json=answer)
    await dryer.poll()
    await hass.async_block_till_done(wait_background_tasks=True)
    await dryer.appliance.updates.async_refresh()
    await hass.async_block_till_done()
    assert dr.async_get(hass).async_get(dryer.id).sw_version == version and len(events) == changes


async def test_new_software_without_a_device(hass: HomeAssistant, dryer: Appliance) -> None:
    dr.async_get(hass).async_remove_device(dryer.id)
    await hass.async_block_till_done()
    dryer.answers["ai getFWVersion"] = httpx2.Response(200, json={"SW": "2.0.0"})
    await dryer.appliance.updates.async_refresh()
    assert dryer.appliance.updates.last_update_success and dryer.appliance.updates.data.installed == "2.0.0"


@pytest.mark.parametrize(("download", "percentage"), [('"50%"', None), ("[1]", None), ("1e999", None), ('"55"', 27), ("55.5", 27), ("null", 0), ("200", 100), ("202", None), ("-10", None), ("1e30", None), (HUGE, None), (f'"{HUGE}"', None)])
async def test_unusable_progress(hass: HomeAssistant, download: str, percentage: int | None) -> None:
    device = Appliance(hass, "Tumbler", "AdoraDry V4000")
    device.api = "1.8.0"
    device.answers["ai getUpdateStatus"] = httpx2.Response(200, text=f'{{"status":"updating","components":[{{"name":"HHG","running":true,"progress":{{"download":{download}}}}}]}}')
    await start(device)
    state = hass.states.get("update.tumbler_software")
    assert state.attributes["in_progress"] and state.attributes["update_percentage"] == percentage


async def test_old_appliance_has_no_update(hass: HomeAssistant) -> None:
    device = Appliance(hass, "Alt", "Adora SLQ")
    device.api = "1.2.0"
    await start(device)
    assert value(hass, "update.alt_software") is None and value(hass, "sensor.alt_cloud_connection") is None and value(hass, "binary_sensor.alt_error") is None

"""WebSocket-Befehle: Stand abonnieren, speichern, prüfen, Konflikte."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.settings import DEVICE

from .common import Appliance, advance, record

MANIFEST = Path(__file__).parents[1] / "custom_components/vzug_panel/manifest.json"


async def ask(client, command: str, **values: Any) -> dict[str, Any]:
    await client.send_json_auto_id({"type": f"vzug_panel/{command}", **values})
    while True:
        answer = await client.receive_json()
        if answer["type"] == "result":
            return answer


async def test_subscribe(hass: HomeAssistant, setup, hass_ws_client, freezer) -> None:
    dryer = Appliance(hass, "Gerät 2", "AdoraDry V6000")
    washer = Appliance(hass)
    registry = dr.async_get(hass)
    await setup()
    registry.async_update_device(dryer.id, name_by_user="Tumbler", area_id=ar.async_get(hass).async_create("Waschküche").id)
    dryer.reachable = False
    await dryer.poll(3)
    await advance(hass, freezer, 10)
    client = await hass_ws_client(hass)
    assert (await ask(client, "subscribe"))["success"]
    data = (await client.receive_json())["event"]
    assert data["routines"] == [] and data["rev"] == 0
    assert [(d["name"], d["kind"], d["area"], d["phase"], d["reachable"]) for d in data["devices"]] == [
        ("Tumbler", "dry", "Waschküche", "idle", False),
        ("Waschmaschine", "wash", None, "idle", True),
    ]
    await washer.run(30)
    data = (await client.receive_json())["event"]
    while data["devices"][1]["phase"] != "running":
        data = (await client.receive_json())["event"]
    assert data["devices"][1]["program"] == "40°C Buntwäsche" and data["devices"][1]["end"]


async def test_own_name(hass: HomeAssistant, setup, hass_ws_client) -> None:
    """Der Anzeigename gilt im Panel. Der aus Home Assistant bleibt bekannt und kommt mit einem leeren Feld zurück."""
    washer = Appliance(hass)
    await setup()
    client, manager = await hass_ws_client(hass), hass.data[DATA_MANAGER]
    for sent, shown in ((" Waschturm ", "Waschturm"), ("  ", "Waschmaschine")):
        assert (await ask(client, "save_device", device_id=washer.id, options={"name": sent}))["success"]
        assert [(item["name"], item["ha_name"]) for item in manager.snapshot()["devices"]] == [(shown, "Waschmaschine")]
    for bad in ("x" * 61, None, 5):
        assert not (await ask(client, "save_device", device_id=washer.id, options={"name": bad}))["success"]


async def test_no_appliance_yet(hass: HomeAssistant, entry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    await ask(client, "subscribe")
    assert (await client.receive_json())["event"] == {"devices": [], "routines": [], "rev": 0, "version": json.loads(MANIFEST.read_text())["version"], "admin": True}


async def test_not_loaded(hass: HomeAssistant, entry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    await hass.config_entries.async_unload(entry.entry_id)
    assert (await ask(client, "subscribe"))["error"]["code"] == "not_loaded"


async def test_choices(hass: HomeAssistant, entry, hass_ws_client) -> None:
    record(hass, "notify", "mobile_app_ben")
    hass.states.async_set("media_player.kueche", "idle", {"friendly_name": "Küche"})
    # Bereich der Entität, sonst jener ihres Geräts: danach filtert das Panel
    areas, entities = ar.async_get(hass), er.async_get(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("test", "melder")})
    dr.async_get(hass).async_update_device(device.id, area_id=areas.async_create("Keller").id)
    for name in ("flur", "tuer"):
        entities.async_get_or_create("binary_sensor", "test", name, suggested_object_id=name, original_name=name, device_id=device.id)
    entities.async_update_entity("binary_sensor.flur", area_id=areas.async_create("Flur").id)
    for name, title, kind in (("tuer", "Tür", "door"), ("flur", "Flur", "motion"), ("akku", "Akku", "battery")):
        hass.states.async_set(f"binary_sensor.{name}", "off", {"friendly_name": title, "device_class": kind})
    result = (await ask(await hass_ws_client(hass), "choices"))["result"]
    assert "notify.mobile_app_ben" in result["notify"] and not {"notify.notify", "notify.send_message", "notify.persistent_notification"} & set(result["notify"])
    # Batterie oder Verbindung zeigen keinen Besuch an
    assert result["visits"] == [{"id": "binary_sensor.flur", "name": "Flur", "kind": "motion", "area": "Flur"}, {"id": "binary_sensor.tuer", "name": "Tür", "kind": "door", "area": "Keller"}]
    assert result["players"] == [{"id": "media_player.kueche", "name": "Küche"}] and result["sounds"]


async def test_save_and_reload(hass: HomeAssistant, setup, hass_ws_client) -> None:
    washer = Appliance(hass)
    await setup()
    client = await hass_ws_client(hass)
    assert (await ask(client, "save_device", device_id=washer.id, options={"color": "#2563eb"}))["success"]
    routine = {"name": " Fertig ", "device_id": washer.id, "event": "done", "steps": [{"type": "wait", "minutes": 5}]}
    assert (await ask(client, "save_routine", rev=0, routine=routine))["success"]
    # Ein zweites offenes Panel kennt den neuen Stand noch nicht: nichts still überschreiben
    assert (await ask(client, "save_routine", rev=0, routine=routine))["error"]["code"] == "conflict"
    assert await hass.config_entries.async_reload(washer.entry.entry_id)
    settings = hass.data[DATA_MANAGER].settings
    assert settings.device(washer.id)["color"] == "#2563eb" and settings.routines[0]["name"] == "Fertig" and settings.rev == 1
    assert (await ask(client, "delete_routine", rev=1, routine_id=settings.routines[0]["id"]))["success"]
    assert settings.routines == []


@pytest.mark.parametrize(
    "step",
    [
        {"type": ["push"]},
        {"type": "push", "targets": []},
        {"type": "push", "targets": ["shell_command.x"]},
        {"type": "sound", "players": ["light.x"], "sound": "bell"},
        {"type": "sound", "players": ["media_player.x"], "sound": "../const"},
        {"type": "action", "entity_id": "light.x", "service": "delete"},
        {"type": "action", "entity_id": "lock.x", "service": "unlock"},
        {"type": "wait", "minutes": 100000},
        {"type": "remind", "targets": ["notify.x"], "unless": ["light.x"]},
        {"type": "group", "steps": []},
        {"type": "group", "steps": [{"type": "remind", "targets": ["notify.x"]}]},
        {"type": "group", "steps": [{"type": "group", "steps": [{"type": "wait", "minutes": 5}]}]},
        {"type": "group", "steps": [{"type": "action", "entity_id": "lock.x", "service": "unlock"}]},
        {"type": "group", "steps": [{"type": "wait", "minutes": 5}], "conditions": [{"type": "quiet", "entities": []}]},
        {"type": "group", "steps": [{"type": "wait", "minutes": 5}], "conditions": [{"type": "quiet", "entities": ["light.x"]}]},
    ],
)
async def test_invalid_steps(hass: HomeAssistant, setup, hass_ws_client, step: dict) -> None:
    washer = Appliance(hass)
    await setup()
    routine = {"name": "x", "device_id": washer.id, "event": "done", "steps": [step]}
    assert (await ask(await hass_ws_client(hass), "save_routine", rev=0, routine=routine))["error"]["code"] == "invalid_format"


async def test_unknown_device(hass: HomeAssistant, entry, hass_ws_client) -> None:
    assert (await ask(await hass_ws_client(hass), "save_device", device_id="weg", options={}))["error"]["code"] == "unknown_device"


async def test_tests_and_acknowledge(hass: HomeAssistant, setup, hass_ws_client) -> None:
    washer = Appliance(hass)
    sent = record(hass, "notify", "ben")
    await setup()
    client = await hass_ws_client(hass)
    step = {"type": "push", "targets": ["notify.ben"], "message": "Hallo"}
    assert (await ask(client, "test_step", device_id=washer.id, step=step))["success"]
    assert (await ask(client, "test_push", device_id=washer.id, options={"recipients": ["notify.ben"], "color": "#db2777", "kind": "dish", "push_details": ["water", "duration", "program"]}))["success"]
    # Der Test zeigt den Entwurf, nicht den gespeicherten Stand
    assert (sent[-1]["data"]["color"], sent[-1]["data"]["notification_icon"]) == ("#db2777", "mdi:dishwasher")
    assert (await ask(client, "test_push", device_id=washer.id, options={"recipients": ["notify.weg"]}))["error"]["code"] == "test_failed"
    assert (await ask(client, "test_routine", routine={"name": "x", "device_id": washer.id, "event": "done", "steps": [step, {"type": "wait", "minutes": 200}]}))["success"]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] for call in sent] == ["Hallo", "Test: The dishes are clean. 46 l, 1:52 h, Test.", "Hallo"]
    await washer.run(5)
    await washer.set(status="Auflockern")
    entries = (await ask(client, "log", device_id=washer.id))["result"]["entries"]
    assert [entry["program"] for entry in entries] == ["40°C Buntwäsche"]
    assert (await ask(client, "acknowledge", device_id=washer.id))["success"] and washer.cycle["phase"] == "idle"


async def test_damaged_store_keeps_the_rest(hass: HomeAssistant, setup, hass_storage) -> None:
    good = {"name": "gut", "device_id": "d", "event": "done", "steps": [{"type": "wait", "minutes": 5}]}
    hass_storage["vzug_panel.settings"] = {"version": 1, "minor_version": 1, "key": "vzug_panel.settings", "data": {"rev": 4, "devices": {"a": {"color": "rot"}}, "routines": [{"x": 1}, good]}}
    hass_storage["vzug_panel.cycles"] = {"version": 1, "minor_version": 1, "key": "vzug_panel.cycles", "data": {"a": "kaputt"}}
    await setup()
    settings = hass.data[DATA_MANAGER].settings
    assert [r["name"] for r in settings.routines] == ["gut"] and settings.devices == {} and settings.rev == 4


async def test_remove_deletes_the_stores(hass: HomeAssistant, setup, hass_storage) -> None:
    washer = Appliance(hass)
    await setup()
    await washer.run(5)
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({}))
    await hass.config_entries.async_remove(washer.entry.entry_id)
    await hass.async_block_till_done()
    assert not [key for key in hass_storage if key.startswith("vzug_panel")]


async def test_open_panel_survives_a_reload(hass: HomeAssistant, setup, hass_ws_client) -> None:
    washer = Appliance(hass)
    await setup()
    client = await hass_ws_client(hass)
    await ask(client, "subscribe")
    await client.receive_json()
    assert await hass.config_entries.async_reload(washer.entry.entry_id)
    assert len((await client.receive_json())["event"]["devices"]) == 1


async def test_order_within_an_area(hass: HomeAssistant, setup, hass_ws_client, freezer) -> None:
    """Bereiche in der Reihenfolge von Home Assistant, darin die eigene; Geräte ohne Bereich zuletzt."""
    a, b, c, free = (Appliance(hass, name) for name in ("Alpha", "Beta", "Celsius", "Ada"))
    await setup()
    areas, registry = ar.async_get(hass), dr.async_get(hass)
    cellar, kitchen = areas.async_create("Waschküche").id, areas.async_create("Küche").id
    for device, area in ((a, cellar), (b, cellar), (c, kitchen)):
        registry.async_update_device(device.id, area_id=area)
    await advance(hass, freezer, 5)
    manager = hass.data[DATA_MANAGER]

    def shown() -> list[tuple[str, str | None]]:
        return [(item["name"], item["area"]) for item in manager.snapshot()["devices"]]

    assert shown() == [("Alpha", "Waschküche"), ("Beta", "Waschküche"), ("Celsius", "Küche"), ("Ada", None)]
    client = await hass_ws_client(hass)
    for ids, ok in (([b.id, a.id], True), (["weg"], False), ([a.id, a.id], False), ([], False)):
        await client.send_json_auto_id({"type": "vzug_panel/save_order", "device_ids": ids})
        assert (await client.receive_json())["success"] is ok
    assert shown() == [("Beta", "Waschküche"), ("Alpha", "Waschküche"), ("Celsius", "Küche"), ("Ada", None)]
    # Ein neuer Name oder eine neue Reihenfolge der Bereiche in Home Assistant erscheint von selbst
    areas.async_update(kitchen, name="Essküche")
    areas.async_reorder([kitchen, cellar])
    await advance(hass, freezer, 5)
    assert shown() == [("Celsius", "Essküche"), ("Beta", "Waschküche"), ("Alpha", "Waschküche"), ("Ada", None)]
    assert await hass.config_entries.async_reload(a.entry.entry_id)
    assert hass.data[DATA_MANAGER].settings.order == [b.id, a.id]


@pytest.mark.parametrize(("step", "key", "action"), [
    ({"type": "push", "targets": ["notify.weg"]}, "test_missing", "notify.weg"),
    ({"type": "push", "targets": ["notify.langsam"]}, "test_timeout", "notify.langsam"),
    ({"type": "push", "targets": ["notify.kaputt"]}, "test_error", "notify.kaputt"),
    ({"type": "action", "entity_id": "light.flur", "service": "turn_on"}, "test_missing", "light.turn_on"),
    ({"type": "sound", "players": ["media_player.weg"], "sound": "bell"}, "test_no_player", None),
    ({"type": "sound", "players": ["media_player.bad"], "sound": "bell"}, "test_player", "bad"),
])
async def test_reason_of_a_failed_test(hass: HomeAssistant, setup, hass_ws_client, monkeypatch, step: dict, key: str, action: str | None) -> None:
    """Das Panel nennt den Grund. Der Text der Ausnahme bleibt draussen: er kann signierte Adressen enthalten."""
    washer = Appliance(hass)
    await setup()

    async def slow(call: Any) -> None:
        await asyncio.sleep(0.2)

    async def broken(call: Any) -> None:
        raise HomeAssistantError("geheim")

    async def fine(call: Any) -> None:
        pass

    hass.services.async_register("notify", "langsam", slow)
    hass.services.async_register("notify", "kaputt", broken)
    for service in ("volume_set", "volume_mute", "media_stop"):
        hass.services.async_register("media_player", service, broken if service == "volume_set" else fine)
    hass.services.async_register("media_player", "play_media", broken)
    hass.states.async_set("media_player.bad", "idle", {"volume_level": 0.2})
    monkeypatch.setattr("custom_components.vzug_panel.calls.SERVICE_TIMEOUT", 0.05)
    monkeypatch.setattr("custom_components.vzug_panel.sounds._base_url", lambda hass: "http://192.0.2.1:8123")
    answer = await ask(await hass_ws_client(hass), "test_step", device_id=washer.id, step=step)
    error = answer["error"]
    assert (error["code"], error["translation_domain"], error["translation_key"]) == ("test_failed", "vzug_panel", key)
    assert (error.get("translation_placeholders") or {}).get("action") == action and "geheim" not in str(answer)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_order_of_areas(hass: HomeAssistant, setup, hass_ws_client) -> None:
    """Zuerst die eigene Reihenfolge, was darin fehlt, folgt jener von Home Assistant; ohne Bereich zuletzt. Auch für Benutzer, die nur lesen."""
    machines = [Appliance(hass, name) for name in ("Waschmaschine", "Geschirrspüler", "Backofen")]
    await setup()
    client, areas = await hass_ws_client(hass), ar.async_get(hass)
    cellar, kitchen = areas.async_create("Waschküche").id, areas.async_create("Küche").id
    for machine, area in zip(machines, (cellar, kitchen, None)):
        dr.async_get(hass).async_update_device(machine.id, area_id=area)
    manager = hass.data[DATA_MANAGER]
    manager.tracker.async_rebuild()

    def shown() -> list[str | None]:
        return [device["area"] for device in manager.view(manager.snapshot())["devices"]]

    async def save(ids: list[str]) -> dict[str, Any]:
        await client.send_json_auto_id({"type": "vzug_panel/save_areas", "area_ids": ids})
        return await client.receive_json()

    assert shown() == ["Waschküche", "Küche", None]
    assert (await save(["", kitchen, cellar]))["success"] and shown() == [None, "Küche", "Waschküche"]
    # Bereiche, die gerade kein Gerät haben, behalten ihren Platz
    assert (await save([kitchen, cellar]))["success"] and manager.settings.areas == ["", kitchen, cellar]
    assert (await save(["fehlt"]))["error"]["code"] == "unknown_area"
    assert not (await save([kitchen, kitchen]))["success"] and not (await save([]))["success"]
    fresh = type(manager.settings)(hass)
    await fresh.async_load()
    assert fresh.areas == ["", kitchen, cellar] and manager.settings.device(machines[0].id) == fresh.device(machines[0].id)

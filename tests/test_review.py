"""Kleine Fehler aus dem Review von 0.13.0, je einer nachgestellt."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import async_capture_events

from custom_components.vzug_panel.const import DATA_MANAGER

from .common import Appliance, advance
from .test_options import command


async def ready(hass: HomeAssistant, device: Appliance) -> Appliance:
    await device.setup()
    await hass.async_block_till_done(wait_background_tasks=True)
    return device


# ----- Laufverfolgung und Abfrage -----


@pytest.mark.parametrize("away", [True, False])
async def test_crease_guard_of_a_switched_off_appliance_ends(hass: HomeAssistant, freezer, setup, away: bool) -> None:
    """Wäsche im Knitterschutz genommen und am Wandschalter ausgeschaltet: nach 12 Stunden gilt sie wie sonst als ausgeräumt."""
    device = Appliance(hass)
    await setup()
    await device.run(5)
    await advance(hass, freezer, 300)
    await device.set(program_end=None, status="Knitterschutz")
    if away:
        await device.set(program="unavailable")
    freezer.tick(11 * 3600)
    await advance(hass, freezer, 60)
    assert device.cycle["phase"] == "crease"
    freezer.tick(3600)
    await advance(hass, freezer, 60)
    assert device.cycle["phase"] == ("idle" if away else "crease")


async def test_nothing_is_read_from_an_absent_appliance(hass: HomeAssistant, setup) -> None:
    """Einstellungen und Software fragen erst wieder, wenn das Gerät zurück ist; ihr letzter Stand bleibt."""
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.api, device.options = "1.8.0", {"U": {"Ton": command("boolean", "Tastenton", "true")}}
    await ready(hass, device)
    await device.set(program="unavailable")
    options, updates = device.appliance.options, device.appliance.updates
    asked: list[str] = []
    device.appliance.client.command = lambda component, command, *_, **__: asked.append(command)
    await options.async_refresh()
    await updates.async_refresh()
    del device.appliance.client.command
    assert not asked and options.data and updates.data.installed == "1.2.3"
    device.options["U"]["Ton"]["value"] = "false"
    await device.standby()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("switch.tumbler_tastenton").state == "off"


async def test_switched_off_during_an_update(hass: HomeAssistant, freezer, setup) -> None:
    device = Appliance(hass)
    device.api = "1.8.0"
    await ready(hass, device)
    updates = device.appliance.updates
    device.update = {**device.update, "status": "downloading"}
    await updates.async_refresh()
    assert updates.update_interval == timedelta(seconds=10)
    # Ein Aussetzer während der Aktualisierung ist normal: weiter hinsehen, aber nicht ohne Ende
    device.reachable = False
    await updates.async_refresh()
    assert updates.update_interval == timedelta(seconds=10)
    freezer.tick(1801)
    await updates.async_refresh()
    assert updates.update_interval == timedelta(hours=6)
    device.reachable, device.update = True, {**device.update, "status": "idle"}
    await device.poll()
    await updates.async_refresh()
    assert updates.data.status["status"] == "idle"


async def test_a_change_while_reading_is_kept(hass: HomeAssistant, setup, monkeypatch) -> None:
    """Rund 20 Anfragen dauern: was inzwischen geschaltet wurde, darf der ältere gelesene Wert nicht zurückstellen."""
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.options = {"U": {"Kind": command("boolean", "Kindersicherung", "false"), "Ton": command("boolean", "Tastenton", "true")}}
    await ready(hass, device)
    client, reached, go = device.appliance.client, asyncio.Event(), asyncio.Event()
    real = client._option

    async def slow(key: str, name: str) -> Any:
        if name == "Ton":
            reached.set()
            await go.wait()
        return await real(key, name)

    monkeypatch.setattr(client, "_option", slow)
    task = hass.async_create_task(device.appliance.options.async_refresh())
    await reached.wait()
    changes = async_capture_events(hass, "state_changed")
    for service, name in (("turn_on", "kindersicherung"), ("turn_off", "tastenton")):
        await hass.services.async_call("switch", service, {"entity_id": f"switch.tumbler_{name}"}, blocking=True)
    device.options["U"]["Ton"]["value"] = "true"  # am Gerät zurückgestellt, bevor es gelesen wird
    go.set()
    await task
    await hass.async_block_till_done()
    assert [e.data["new_state"].state for e in changes if e.data["entity_id"] == "switch.tumbler_kindersicherung"] == ["on"]
    assert hass.states.get("switch.tumbler_tastenton").state == "on"


async def test_only_its_own_sensors_are_written(hass: HomeAssistant, setup, monkeypatch) -> None:
    washer = Appliance(hass)
    Appliance(hass, "Tumbler", "AdoraDry")
    await setup()
    written: list[str] = []
    for item in hass.data["entity_components"]["sensor"].entities:
        if item.platform.platform_name == "vzug_panel":
            monkeypatch.setattr(item, "async_write_ha_state", lambda name=item.entity_id: written.append(name))
    hass.data[DATA_MANAGER].tracker.async_evaluate(washer.id)
    assert written and all("waschmaschine" in name for name in written)
    written.clear()
    hass.data[DATA_MANAGER].async_changed()
    assert any("tumbler" in name for name in written)


async def test_preselected_start_does_not_swing_between_two_minutes(hass: HomeAssistant, freezer, setup) -> None:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    device = Appliance(hass, "Spüler", "AdoraDish V6000")
    device.kind, device.programs = "GS", {50: {"id": 50, "name": "Eco", "status": "idle"}}
    device.program, device.selected = "Eco", {"id": 50, "name": "Eco", "status": "timed", "starttime": {"act": 7200}}
    await ready(hass, device)
    entity = next(e.entity_id for e in er.async_get(hass).entities.values() if e.translation_key == "program_start")
    assert hass.states.get(entity).state == "2026-12-23T10:00:00+00:00"
    device.selected["starttime"]["act"] = 7199
    await device.poll()
    assert hass.states.get(entity).state == "2026-12-23T10:00:00+00:00"
    device.selected["starttime"]["act"] = 10800
    await device.poll()
    assert hass.states.get(entity).state == "2026-12-23T11:00:00+00:00"


@pytest.mark.parametrize("together", [True, False])
async def test_last_two_unloaded_together(hass: HomeAssistant, setup, together: bool) -> None:
    devices = Appliance(hass), Appliance(hass, "Tumbler", "AdoraDry")
    await setup()
    calls = [lambda d=d: hass.config_entries.async_unload(d.entry.entry_id) for d in devices]
    if together:
        assert all(await asyncio.gather(*(call() for call in calls)))
    else:
        assert all([await call() for call in calls])
    assert DATA_MANAGER not in hass.data
    for device in devices:
        assert await hass.config_entries.async_setup(device.entry.entry_id)
    assert len(hass.data[DATA_MANAGER].tracker.machines) == 2


async def test_open_panel_hears_only_of_changes(hass: HomeAssistant, setup, hass_ws_client, hass_admin_user) -> None:
    washer = Appliance(hass)
    await setup()
    client, manager = await hass_ws_client(hass), hass.data[DATA_MANAGER]
    await client.send_json_auto_id({"type": "vzug_panel/subscribe"})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["event"]["admin"]

    async def heard() -> list[dict[str, Any]]:
        """Alles, was vor der Antwort auf einen Ping ankommt."""
        await hass.async_block_till_done()
        await client.send_json_auto_id({"type": "ping"})
        found = []
        while (message := await client.receive_json())["type"] != "pong":
            found.append(message["event"])
        return found

    await washer.poll()
    await washer.poll()
    assert await heard() == []
    await washer.run(30)
    assert (await heard())[-1]["devices"][0]["phase"] == "running"
    # Wer das Recht verliert, bekommt die gekürzte Fassung auch ohne Änderung am Gerät
    hass_admin_user.groups = []
    hass_admin_user.invalidate_cache()
    manager.async_changed()
    (event,) = await heard()
    assert event["admin"] is False and "routines" not in event

"""Routinen: Auslöser, Bedingungen, Schritte, Fehler."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel import calls as calls_module
from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.settings import ROUTINE

from .common import Appliance, advance, record

PUSH = {"type": "push", "targets": ["notify.ben"]}
LAMP = {"type": "action", "entity_id": "light.kueche", "service": "turn_on"}


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    await hass.config.async_update(time_zone="UTC", language="de")
    machine = Appliance(hass)
    machine.sent, machine.lamp = record(hass, "notify", "ben"), record(hass, "light", "turn_on")
    await setup()
    await machine.note("Programm 30°C beendet")
    await machine.standby()
    return machine


async def routine(hass: HomeAssistant, machine: Appliance, steps: list[dict[str, Any]], event: str = "done", **values: Any) -> None:
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": machine.id, "event": event, "steps": steps, **values}), settings.rev)


async def finish(hass: HomeAssistant, machine: Appliance, freezer) -> None:
    await machine.run(5)
    freezer.tick(60)
    await machine.note()
    await machine.standby()
    await hass.async_block_till_done()


async def test_steps_in_order(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await routine(hass, washer, [PUSH, {"type": "wait", "minutes": 1}, LAMP])
    manager = hass.data[DATA_MANAGER]
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        assert washer.sent and not washer.lamp

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert slept == [60] and washer.lamp == [{"entity_id": "light.kueche"}]
    assert manager.routines._runs == {}


async def test_failing_step_does_not_stop_the_rest(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    async def fail(call) -> None:
        raise HomeAssistantError("geheime Adresse")

    hass.services.async_register("switch", "turn_on", fail)
    await routine(hass, washer, [{"type": "action", "entity_id": "switch.x", "service": "turn_on"}, {"type": "action", "entity_id": "scene.x", "service": "turn_on"}, LAMP])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(washer.lamp) == 1


async def test_dead_target_has_a_limit(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    async def hang(call) -> None:
        await asyncio.sleep(1)

    hass.services.async_register("light", "turn_on", hang)
    assert await calls_module.async_bounded_call(hass, "light", "turn_on", {}, timeout=0.01) is False
    assert "did not answer" in caplog.text


@pytest.mark.parametrize(
    ("condition", "met"),
    [
        ({"type": "time", "from": "07:00", "to": "22:00"}, True),
        ({"type": "time", "from": "09:00", "to": "22:00"}, False),
        ({"type": "home"}, True),
        ({"type": "state", "entity_id": "sun.sun", "state": "above"}, True),
        ({"type": "state", "entity_id": "sun.weg", "state": "above"}, False),
    ],
)
async def test_conditions(hass: HomeAssistant, washer: Appliance, freezer, condition: dict, met: bool) -> None:
    hass.states.async_set("person.anna", "home")
    hass.states.async_set("sun.sun", "above")
    await routine(hass, washer, [LAMP], conditions=[condition])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert bool(washer.lamp) is met


async def test_nobody_home(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    hass.states.async_set("person.anna", "not_home")
    await routine(hass, washer, [LAMP], conditions=[{"type": "home"}])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert washer.lamp == []


async def test_soon_fires_once_per_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await routine(hass, washer, [PUSH], "soon", minutes=10)
    await washer.run(30)
    await advance(hass, freezer, 18 * 60)
    assert washer.sent == []
    await advance(hass, freezer, 10 * 60)
    assert [call["message"] for call in washer.sent] == ["In 10 Min. fertig."]


async def test_disabled_and_paused(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await routine(hass, washer, [LAMP], enabled=False)
    await routine(hass, washer, [LAMP])
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_device(washer.id, {**settings.device(washer.id), "paused": True})
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert washer.lamp == []


async def test_remind_until_unloaded(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    manager = hass.data[DATA_MANAGER]
    count = 0

    async def sleep(seconds: float) -> None:
        nonlocal count
        count += 1
        if count == 3:
            manager.tracker.async_acknowledge(washer.id)

    await routine(hass, washer, [{"type": "remind", "targets": ["notify.ben"], "minutes": 5, "times": 10}])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] for call in washer.sent].count("Wartet noch aufs Ausräumen.") == 2


async def test_routine_reminder_ends_with_a_visit(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    motion = "binary_sensor.bewegung"
    hass.states.async_set(motion, "off")
    count = 0

    async def sleep(seconds: float) -> None:
        nonlocal count
        count += 1
        if count == 2:
            hass.states.async_set(motion, "on")
            await asyncio.sleep(0)

    await routine(hass, washer, [{"type": "remind", "targets": ["notify.ben"], "minutes": 5, "times": 10, "unless": [motion]}])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] for call in washer.sent].count("Wartet noch aufs Ausräumen.") == 1


@pytest.mark.parametrize(("start", "end", "sounds"), [("07:00", "21:00", 1), ("10:00", "21:00", 0), ("22:00", "07:00", 0)])
async def test_hours_of_one_step(hass: HomeAssistant, washer: Appliance, freezer, start: str, end: str, sounds: int) -> None:
    """Um 8 Uhr fertig: nur der Schritt ausserhalb seiner Zeit entfällt, die anderen laufen weiter. Der Test von Hand gilt immer."""
    await routine(hass, washer, [{**LAMP, "hours": {"from": start, "to": end}}, PUSH])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (len(washer.lamp), len(washer.sent)) == (sounds, 1)
    manager = hass.data[DATA_MANAGER]
    manager.routines.async_run(manager.settings.routines[0], manager.tracker.machines[washer.id], washer.cycle, test=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(washer.lamp) == sounds + 1


async def test_reminder_waits_for_its_hours(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Ausserhalb der Stunden verfällt keine Erinnerung: sie wartet bis zum nächsten Beginn, wie die Ruhezeit der allgemeinen Meldung."""
    await routine(hass, washer, [{"type": "remind", "targets": PUSH["targets"], "minutes": 60, "times": 3, "hours": {"from": "15:00", "to": "17:30"}}])
    sent = []

    async def sleep(seconds: float) -> None:
        sent.append((len(washer.sent), dt_util.utcnow().strftime("%H:%M")))
        freezer.tick(seconds)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    # Fertig um 08:05: eine Stunde, dann bis 15:00; danach stündlich
    assert [count for count, _ in sent] == [0, 0, 1, 2] and [at for _, at in sent][2:] == ["15:00", "16:00"]
    assert [call["message"] for call in washer.sent] == ["Wartet noch aufs Ausräumen."] * 3


async def test_reminder_unloaded_while_waiting_for_its_hours(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await routine(hass, washer, [{"type": "remind", "targets": PUSH["targets"], "minutes": 60, "times": 3, "hours": {"from": "20:00", "to": "21:00"}}])

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)
        if dt_util.utcnow().hour == 20:
            hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] for call in washer.sent if call["message"] != "clear_notification"] == []

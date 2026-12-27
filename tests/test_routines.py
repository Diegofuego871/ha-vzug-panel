"""Routinen: Auslöser, Bedingungen, Schritte, Fehler."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
import voluptuous as vol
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


async def test_soon_comes_close_to_the_chosen_time(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Bei "2 Minuten vor dem Ende" zählt nicht erst die nächste volle Minute."""
    await routine(hass, washer, [PUSH], "soon", minutes=2)
    freezer.tick(85)
    await advance(hass, freezer, 5)  # der Takt läuft neben den vollen Minuten
    await washer.run(10)
    end = dt_util.parse_datetime(washer.cycle["end"])
    while not washer.sent:
        assert dt_util.utcnow() < end
        await advance(hass, freezer, 5)
    assert 100 <= (end - dt_util.utcnow()).total_seconds() <= 120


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


# ----- Gruppe "Wiederholen" -----

MOTION = "binary_sensor.waschkueche"
QUIET = {"type": "quiet", "entities": [MOTION]}
REMINDER = "Wartet noch aufs Ausräumen."


async def run_group(hass: HomeAssistant, machine: Appliance, freezer, group: dict[str, Any], events: dict[int, Any] | None = None, *, event: str = "done", start: Any = None) -> list[str]:
    """Führt eine Gruppe aus; `events` geschieht während der soundsovielten Pause. Ergibt die Uhrzeit nach jeder Pause."""
    clock: list[str] = []

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)
        if action := (events or {}).get(len(clock) + 1):
            action()
            await asyncio.sleep(0)
        clock.append(dt_util.utcnow().strftime("%H:%M"))

    await routine(hass, machine, [{"type": "group", "minutes": 30, "times": 3, "steps": [LAMP], **group}], event)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await (start or finish)(hass, machine, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    return clock


async def test_group_repeats_all_its_steps(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Einmal und dreimal wieder; ohne eigenen Text wird aus der Fertig-Meldung danach eine Erinnerung."""
    clock = await run_group(hass, washer, freezer, {"steps": [PUSH, LAMP]})
    assert clock == ["08:31", "09:01", "09:31"] and len(washer.lamp) == 4
    messages = [call["message"] for call in washer.sent]
    assert messages[0].startswith("Die Wäsche ist fertig.") and messages[1:] == [REMINDER] * 3


async def test_flow_goes_on_after_the_group(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    order: list[str] = []
    hass.services.async_register("light", "turn_on", lambda call: order.append("light"))
    hass.services.async_register("notify", "ben", lambda call: order.append("push"))

    async def sleep(seconds: float) -> None:
        return

    await routine(hass, washer, [{"type": "group", "minutes": 5, "times": 1, "steps": [LAMP]}, PUSH])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert order[-3:] == ["light", "light", "push"]


@pytest.mark.parametrize("minutes", [0, 20])
async def test_group_ends_with_motion(hass: HomeAssistant, washer: Appliance, freezer, minutes: int) -> None:
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})

    def visit() -> None:
        hass.states.async_set(MOTION, "on", {"device_class": "motion"})
        hass.states.async_set(MOTION, "off", {"device_class": "motion"})

    assert len(await run_group(hass, washer, freezer, {"conditions": [{**QUIET, "minutes": minutes}]}, {2: visit})) == 2
    assert len(washer.lamp) == 2


async def test_motion_right_now_counts(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Der Melder zeigt schon seit vor dem Ende Bewegung: da ist jemand."""
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await run_group(hass, washer, freezer, {"conditions": [QUIET]})
    assert len(washer.lamp) == 1


async def test_open_door_is_no_visit(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Eine Tür, die offen steht, heisst nicht, dass jemand da ist."""
    hass.states.async_set(MOTION, "on", {"device_class": "door"})
    await run_group(hass, washer, freezer, {"conditions": [QUIET]})
    assert len(washer.lamp) == 4


async def test_dead_sensor_does_not_silence_the_group(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    events = {1: lambda: hass.states.async_set(MOTION, "unavailable"), 2: lambda: hass.states.async_set(MOTION, "on", {"device_class": "door"})}
    await run_group(hass, washer, freezer, {"conditions": [QUIET, {**QUIET, "minutes": 5}]}, events)
    assert len(washer.lamp) == 4


async def test_group_ends_when_unloaded(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await run_group(hass, washer, freezer, {}, {2: lambda: hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)})
    assert len(washer.lamp) == 2


async def test_unloaded_in_the_middle_of_the_group(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await run_group(hass, washer, freezer, {"steps": [{"type": "wait", "minutes": 5}, LAMP]}, {1: lambda: hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)})
    assert washer.lamp == []


async def test_group_waits_for_its_time(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    clock = await run_group(hass, washer, freezer, {"minutes": 60, "conditions": [{"type": "time", "from": "12:00", "to": "14:30"}]})
    assert clock == ["09:01", "12:00", "13:00", "14:00"] and len(washer.lamp) == 4


async def test_two_times_that_never_meet(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Zwei Zeiträume ohne Überschneidung: die Gruppe wartet, endet aber mit dem Ausräumen."""
    never = [{"type": "time", "from": "10:00", "to": "11:00"}, {"type": "time", "from": "12:00", "to": "13:00"}]
    await run_group(hass, washer, freezer, {"conditions": never}, {6: lambda: hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)})
    assert len(washer.lamp) == 1


async def test_group_while_running(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Auch nach dem Start: solange das Programm läuft und seit dem Start niemand da war."""
    async def begin(hass: HomeAssistant, machine: Appliance, freezer) -> None:
        await machine.run(600)

    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    await run_group(hass, washer, freezer, {"conditions": [QUIET]}, {3: lambda: hass.states.async_set(MOTION, "on", {"device_class": "motion"})}, event="start", start=begin)
    assert len(washer.lamp) == 3


async def test_trial_run_of_a_group(hass: HomeAssistant, washer: Appliance) -> None:
    """Beim Testen läuft die Gruppe einmal, ohne Bedingungen und ohne zu warten."""
    group = {"type": "group", "conditions": [{"type": "home"}], "steps": [{"type": "wait", "minutes": 200}, LAMP]}
    manager = hass.data[DATA_MANAGER]
    manager.routines.async_run(ROUTINE({"name": "x", "device_id": washer.id, "event": "done", "steps": [group]}), manager.tracker.machines[washer.id], washer.cycle, test=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(washer.lamp) == 1


async def test_state_for_a_while(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    hass.states.async_set("light.flur", "off")
    await routine(hass, washer, [LAMP], conditions=[{"type": "state", "entity_id": "light.flur", "state": "off", "minutes": 30}])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert washer.lamp == []
    freezer.tick(1800)
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(washer.lamp) == 1


async def test_group_decides_for_its_phone(hass: HomeAssistant, washer: Appliance) -> None:
    """Eine Meldung in einer Gruppe erinnert schon: weder die allgemeine Meldung noch die allgemeine Erinnerung kommt dazu."""
    await routine(hass, washer, [{"type": "group", "steps": [PUSH]}])
    routines = hass.data[DATA_MANAGER].routines
    assert routines.decided(washer.id, "push") == routines.decided(washer.id, "remind") == routines.targets(washer.id) == {"notify.ben"}


@pytest.mark.parametrize(("steps", "values"), [
    ([LAMP], {}),
    ([{"type": "group", "steps": [LAMP]}], {}),
    ([PUSH], {"event": "start"}),
    ([PUSH], {"event": "soon"}),
    ([PUSH], {"event": "crease"}),
    ([PUSH], {"enabled": False}),
])
async def test_never_silences_without_a_push_at_the_end(hass: HomeAssistant, washer: Appliance, steps: list[dict[str, Any]], values: dict[str, Any]) -> None:
    """Nur eine eingeschaltete Fertig-Routine mit Pushmeldung ersetzt die allgemeine Meldung und Erinnerung."""
    await routine(hass, washer, steps, **values)
    routines = hass.data[DATA_MANAGER].routines
    assert routines.decided(washer.id, "push") == routines.decided(washer.id, "remind") == set()


# ----- Bedingung "X Minuten danach" -----

async def run_after(hass: HomeAssistant, machine: Appliance, freezer, conditions: list[dict[str, Any]], during: Any = None, *, event: str = "done") -> list[float]:
    """Führt eine Routine mit "20 Minuten danach" aus; `during` geschieht während des Wartens. Ergibt die Wartezeiten in Minuten."""
    waited: list[float] = []

    async def sleep(seconds: float) -> None:
        waited.append(round(seconds / 60, 1))
        assert not machine.lamp
        freezer.tick(seconds)
        if during:
            await during()

    await routine(hass, machine, [LAMP], event, conditions=[*conditions, {"type": "after", "minutes": 20}])
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        if event == "start":
            await machine.run(90)
        else:
            await finish(hass, machine, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    return waited


@pytest.mark.parametrize("event", ["done", "start"])
async def test_after_waits_then_runs_once(hass: HomeAssistant, washer: Appliance, freezer, event: str) -> None:
    assert await run_after(hass, washer, freezer, [], event=event) == [20] and len(washer.lamp) == 1


@pytest.mark.parametrize("visit", [False, True])
async def test_after_and_nobody_there(hass: HomeAssistant, washer: Appliance, freezer, visit: bool) -> None:
    """Beides muss stimmen, und geprüft wird erst nach den Minuten: wer inzwischen da war, wird nicht mehr erinnert."""
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})

    async def during() -> None:
        if visit:
            hass.states.async_set(MOTION, "on", {"device_class": "motion"})
            hass.states.async_set(MOTION, "off", {"device_class": "motion"})
            await asyncio.sleep(0)

    assert await run_after(hass, washer, freezer, [QUIET], during) == [20]
    assert len(washer.lamp) == (0 if visit else 1)


@pytest.mark.parametrize("what", ["emptied", "deleted", "off", "paused"])
async def test_after_ends_early(hass: HomeAssistant, washer: Appliance, freezer, what: str) -> None:
    manager = hass.data[DATA_MANAGER]

    async def during() -> None:
        settings = manager.settings
        if what == "emptied":
            manager.tracker.async_acknowledge(washer.id)
        elif what == "deleted":
            await settings.async_delete_routine(settings.routines[0]["id"], settings.rev)
        elif what == "off":
            await settings.async_save_routine({**settings.routines[0], "enabled": False}, settings.rev)
        else:
            await settings.async_save_device(washer.id, {**settings.device(washer.id), "paused": True})

    await run_after(hass, washer, freezer, [], during)
    assert washer.lamp == []


async def test_after_not_in_groups(hass: HomeAssistant) -> None:
    """In einer Gruppe bestimmt schon der Abstand, wann geprüft wird."""
    group = {"type": "group", "minutes": 30, "times": 3, "steps": [LAMP], "conditions": [{"type": "after", "minutes": 20}]}
    with pytest.raises(vol.Invalid):
        ROUTINE({"name": "x", "device_id": "x", "event": "done", "steps": [group]})


@pytest.mark.parametrize("changed", [None, "before", "during"])
async def test_state_since_the_end(hass: HomeAssistant, washer: Appliance, freezer, changed: str | None) -> None:
    """Der Wert muss seit dem Programmende ohne Unterbruch gelten, auch wenn er jetzt wieder stimmt."""

    def flip() -> None:
        hass.states.async_set("switch.x", "on")
        hass.states.async_set("switch.x", "off")

    async def during() -> None:
        if changed == "during":
            flip()
        freezer.tick(1)

    hass.states.async_set("switch.x", "off")
    if changed == "before":
        freezer.tick(60)
        flip()
    freezer.tick(1)
    await run_after(hass, washer, freezer, [{"type": "state", "entity_id": "switch.x", "state": "off", "since": True}], during)
    assert len(washer.lamp) == (0 if changed == "during" else 1)


@pytest.mark.parametrize(("offset", "ran"), [(-1, 1), (30, 0)])
async def test_state_since_the_start(hass: HomeAssistant, washer: Appliance, freezer, offset: int, ran: int) -> None:
    """Solange das Programm läuft, zählt der Start."""
    start = dt_util.utcnow()
    hass.states.async_set("switch.x", "off", timestamp=start.timestamp() + offset)
    conditions = [{"type": "state", "entity_id": "switch.x", "state": "off", "since": True}]
    assert hass.data[DATA_MANAGER].routines.conditions_met(ROUTINE({"name": "x", "device_id": "x", "event": "soon", "steps": [LAMP], "conditions": conditions})["conditions"], {"phase": "running", "start": start.isoformat(), "finished": None}) is bool(ran)

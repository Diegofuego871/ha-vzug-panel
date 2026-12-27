"""Routinen über einen Neustart hinweg: weiter, wo sie standen, nichts doppelt, nichts Veraltetes."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vzug_panel.const import DATA_MANAGER, STORE_RUNS
from custom_components.vzug_panel.settings import DEVICE, ROUTINE

from .common import Appliance, record

LAMP = {"type": "action", "entity_id": "light.kueche", "service": "turn_on"}
SCENE = {"type": "action", "entity_id": "scene.abend", "service": "turn_on"}
WAIT = {"type": "wait", "minutes": 20}
MOTION = "binary_sensor.bewegung"
QUIET = {"type": "quiet", "entities": [MOTION], "minutes": 0}


class Clock:
    """Pausen der Routinen enden, wenn die Uhr des Tests so weit ist."""

    def __init__(self) -> None:
        self.waiting: list[tuple[float, asyncio.Future[None]]] = []

    async def sleep(self, seconds: float) -> None:
        done = asyncio.get_running_loop().create_future()
        self.waiting.append((dt_util.utcnow().timestamp() + seconds, done))
        await done

    async def go(self, hass: HomeAssistant, freezer, minutes: float) -> None:
        for _ in range(int(minutes * 2)):
            freezer.tick(30)
            for item in [i for i in self.waiting if i[0] <= dt_util.utcnow().timestamp()]:
                self.waiting.remove(item)
                if not item[1].done():
                    item[1].set_result(None)
            await hass.async_block_till_done()
            for _ in range(5):
                await asyncio.sleep(0)
            await hass.async_block_till_done()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    found = Clock()
    monkeypatch.setattr("custom_components.vzug_panel.routines._sleep", found.sleep)
    return found


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup, clock: Clock) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    await hass.config.async_update(time_zone="UTC", language="de")
    machine = Appliance(hass)
    machine.sent, machine.lamp, machine.scene = record(hass, "notify", "ben"), record(hass, "light", "turn_on"), record(hass, "scene", "turn_on")
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    await setup()
    await machine.note("Programm 30°C beendet")
    await machine.standby()
    return machine


async def begin(hass: HomeAssistant, machine: Appliance, freezer, clock: Clock, steps: list[dict[str, Any]], **values: Any) -> None:
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": machine.id, "event": "done", "steps": steps, **values}), settings.rev)
    await machine.run(5)
    freezer.tick(60)
    await machine.note()
    await machine.standby()
    await clock.go(hass, freezer, 1)


async def restart(hass: HomeAssistant, machine: Appliance, freezer, clock: Clock, minutes: float = 1, *, starting: bool = False) -> None:
    assert await hass.config_entries.async_unload(machine.entry.entry_id)
    clock.waiting.clear()
    freezer.tick(minutes * 60)
    if starting:
        hass.set_state(CoreState.not_running)
    assert await hass.config_entries.async_setup(machine.entry.entry_id)
    await hass.async_block_till_done()


async def test_wait_goes_on(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Was vor dem Neustart geschah, geschieht nicht nochmals; die Wartezeit läuft weiter, statt neu zu beginnen."""
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    assert len(washer.lamp) == 1
    await clock.go(hass, freezer, 9)
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 7)
    assert not washer.scene
    await clock.go(hass, freezer, 3)
    assert len(washer.lamp) == len(washer.scene) == 1
    assert hass.data[DATA_MANAGER].routines._runs == {} == hass.data[DATA_MANAGER].routines._records


async def test_twice_in_a_row(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    for _ in range(3):
        await clock.go(hass, freezer, 3)
        await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 12)
    assert len(washer.lamp) == len(washer.scene) == 1


async def test_reminders_are_counted_on(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    remind = {"type": "remind", "targets": ["notify.ben"], "minutes": 10, "times": 3, "unless": []}
    await begin(hass, washer, freezer, clock, [remind])
    await clock.go(hass, freezer, 12)
    assert len(washer.sent) == 1
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 60)
    assert len(washer.sent) == 3


@pytest.mark.parametrize("visit", [False, True])
async def test_group_goes_on(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, visit: bool) -> None:
    await begin(hass, washer, freezer, clock, [{"type": "group", "minutes": 10, "times": 3, "conditions": [QUIET], "steps": [LAMP]}, SCENE])
    await clock.go(hass, freezer, 12)
    assert len(washer.lamp) == 2
    if visit:
        for state in ("on", "off"):
            hass.states.async_set(MOTION, state, {"device_class": "motion"})
        await hass.async_block_till_done()
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 60)
    assert len(washer.lamp) == (2 if visit else 4) and len(washer.scene) == 1


async def test_in_the_middle_of_a_round(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    await begin(hass, washer, freezer, clock, [{"type": "group", "minutes": 30, "times": 1, "steps": [LAMP, {"type": "wait", "minutes": 5}, SCENE]}])
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 6)
    assert len(washer.lamp) == len(washer.scene) == 1
    await clock.go(hass, freezer, 60)
    assert len(washer.lamp) == len(washer.scene) == 2


async def test_visit_while_running_is_remembered(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    settings = hass.data[DATA_MANAGER].settings
    group = {"type": "group", "minutes": 10, "times": 3, "conditions": [QUIET], "steps": [LAMP]}
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": washer.id, "event": "start", "steps": [group]}), settings.rev)
    await washer.run(300)
    await clock.go(hass, freezer, 2)
    for state in ("on", "off"):
        hass.states.async_set(MOTION, state, {"device_class": "motion"})
    await clock.go(hass, freezer, 1)
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 30)
    assert len(washer.lamp) == 1


async def test_minutes_after_the_end(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    await begin(hass, washer, freezer, clock, [LAMP], conditions=[{"type": "after", "minutes": 20}])
    await clock.go(hass, freezer, 5)
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 10)
    assert not washer.lamp
    await clock.go(hass, freezer, 5)
    assert len(washer.lamp) == 1


async def test_waits_until_home_assistant_is_ready(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Telefone, Medienplayer und Melder sind beim Start noch nicht da; danach bekommen sie noch eine Minute."""
    await begin(hass, washer, freezer, clock, [WAIT, SCENE])
    await restart(hass, washer, freezer, clock, 25, starting=True)
    await clock.go(hass, freezer, 3)
    assert not washer.scene
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await clock.go(hass, freezer, 0.5)
    assert not washer.scene
    await clock.go(hass, freezer, 1)
    assert len(washer.scene) == 1


@pytest.mark.parametrize("steps", [[WAIT, SCENE], [{"type": "group", "minutes": 20, "times": 2, "steps": [SCENE]}]])
async def test_long_gone(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, steps: list[dict[str, Any]]) -> None:
    """Stundenlang aus: ein Schritt für damals verfällt, eine Erinnerung nicht, solange die Wäsche noch wartet."""
    await begin(hass, washer, freezer, clock, steps)
    before = len(washer.scene)
    await restart(hass, washer, freezer, clock, 5 * 60)
    await clock.go(hass, freezer, 60)
    assert len(washer.scene) - before == (0 if steps[0] is WAIT else 2)


@pytest.mark.parametrize("change", ["unloaded", "steps", "disabled", "deleted"])
async def test_no_longer_wanted(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, change: str) -> None:
    await begin(hass, washer, freezer, clock, [{"type": "group", "minutes": 10, "times": 2, "steps": [LAMP]}])
    manager = hass.data[DATA_MANAGER]
    (saved,) = manager.settings.routines
    if change == "unloaded":
        manager.tracker.async_acknowledge(washer.id)
    elif change == "deleted":
        await manager.settings.async_delete_routine(saved["id"], manager.settings.rev)
    else:
        await manager.settings.async_save_routine(ROUTINE({**saved, **({"enabled": False} if change == "disabled" else {"steps": [SCENE, LAMP]})}), manager.settings.rev)
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 60)
    assert len(washer.lamp) == 1 and not washer.scene and hass.data[DATA_MANAGER].routines._records == {}


async def test_next_run_wins(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """War während des Neustarts schon die nächste Wäsche fertig, gilt nur noch deren Ablauf."""
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    await washer.run(5)
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    clock.waiting.clear()
    freezer.tick(300)
    washer.notes.insert(0, {"date": dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "message": "Programm 60°C beendet"})
    washer.program, washer.end = "standby", None
    assert await hass.config_entries.async_setup(washer.entry.entry_id)
    await clock.go(hass, freezer, 40)
    assert len(washer.lamp) == 2 and len(washer.scene) == 1


async def test_written_when_home_assistant_stops(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, hass_storage) -> None:
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    freezer.tick(5)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    (run,) = hass_storage[STORE_RUNS]["data"]["runs"].values()
    assert run["step"] == 1 and run["until"].startswith("2026-12-23T08:2")


async def test_visits_written_when_home_assistant_stops(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, hass_storage) -> None:
    """Ein Besuch allein bestellt kein Speichern: ohne das beim Beenden wüsste nach dem Neustart niemand davon."""

    async def saved() -> dict[str, Any]:
        freezer.tick(5)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        return hass_storage[STORE_RUNS]["data"]

    group = {"type": "group", "minutes": 20, "times": 3, "conditions": [{**QUIET, "minutes": 30}], "steps": [LAMP]}
    await begin(hass, washer, freezer, clock, [group])
    await saved()
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    hass.states.async_set(MOTION, "off", {"device_class": "motion"})
    data = await saved()
    assert data["runs"] and data["visits"] == {}
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    data = await saved()
    assert data["runs"] and list(data["visits"]) == [MOTION]


@pytest.mark.parametrize("damage", ["kaputt", {"runs": {"x": 5}}, {"runs": {"x": {"step": "a"}}, "visits": 3}])
async def test_damaged_store(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, hass_storage, damage: Any) -> None:
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    hass_storage[STORE_RUNS]["data"] = damage
    assert await hass.config_entries.async_setup(washer.entry.entry_id)
    await clock.go(hass, freezer, 30)
    assert not washer.scene


async def test_a_trial_is_not_continued(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    manager = hass.data[DATA_MANAGER]
    manager.routines.async_run(ROUTINE({"name": "x", "device_id": washer.id, "event": "done", "steps": [LAMP]}), manager.tracker.machines[washer.id], washer.cycle, test=True)
    assert manager.routines._records == {}


# ----- Anhalten: Pausieren, Ausschalten, Löschen; Testlauf neben dem echten Lauf -----

LONG = {
    "warten": [LAMP, WAIT, SCENE],
    "erinnern": [LAMP, {"type": "remind", "targets": ["notify.ben"], "minutes": 10, "times": 3, "unless": []}, SCENE],
    "wiederholen": [{"type": "group", "minutes": 10, "times": 5, "steps": [LAMP]}, SCENE],
}


async def stop(hass: HomeAssistant, machine: Appliance, how: str) -> None:
    settings = hass.data[DATA_MANAGER].settings
    (saved,) = settings.routines
    if how == "pausiert":
        await settings.async_save_device(machine.id, DEVICE({"paused": True}))
    elif how == "gelöscht":
        await settings.async_delete_routine(saved["id"], settings.rev)
    else:
        await settings.async_save_routine(ROUTINE({**saved, "enabled": False}), settings.rev)
    await hass.async_block_till_done()


@pytest.mark.parametrize("how", ["pausiert", "ausgeschaltet", "gelöscht"])
@pytest.mark.parametrize("steps", LONG)
async def test_stops_at_once(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, steps: str, how: str) -> None:
    await begin(hass, washer, freezer, clock, LONG[steps])
    await stop(hass, washer, how)
    manager = hass.data[DATA_MANAGER]
    await clock.go(hass, freezer, 0.5)
    assert manager.routines._runs == {} == manager.routines._records
    await clock.go(hass, freezer, 70)
    assert (len(washer.lamp), len(washer.scene), len(washer.sent)) == (1, 0, 0)
    # Auch nach dem Weiterführen und einem Neustart beginnt es nicht mitten im alten Ablauf
    if how == "pausiert":
        await manager.settings.async_save_device(washer.id, DEVICE({}))
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 30)
    assert (len(washer.lamp), len(washer.scene), len(washer.sent)) == (1, 0, 0)


async def test_other_changes_stop_nothing(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Farbe, Reihenfolge und eine andere Routine gehen den laufenden Ablauf nichts an."""
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_device(washer.id, DEVICE({"color": "#2563eb"}))
    await settings.async_save_order([washer.id])
    await settings.async_save_routine(ROUTINE({"name": "Andere", "device_id": washer.id, "event": "start", "enabled": False, "steps": [LAMP]}), settings.rev)
    await settings.async_save_routine(ROUTINE({**settings.routines[0], "name": "Neuer Name"}), settings.rev)
    await clock.go(hass, freezer, 25)
    assert len(washer.lamp) == len(washer.scene) == 1


async def test_paused_while_home_assistant_was_off(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, hass_storage) -> None:
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    hass_storage["vzug_panel.settings"]["data"]["devices"] = {washer.id: DEVICE({"paused": True})}
    clock.waiting.clear()
    assert await hass.config_entries.async_setup(washer.entry.entry_id)
    await clock.go(hass, freezer, 30)
    assert not washer.scene


async def test_a_trial_runs_beside_the_real_run(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    await begin(hass, washer, freezer, clock, LONG["wiederholen"])
    manager = hass.data[DATA_MANAGER]
    manager.routines.async_run(manager.settings.routines[0], manager.tracker.machines[washer.id], washer.cycle, test=True)
    await clock.go(hass, freezer, 1)
    assert (len(washer.lamp), len(washer.scene)) == (2, 1)
    await clock.go(hass, freezer, 70)
    assert (len(washer.lamp), len(washer.scene)) == (7, 2)
    assert manager.routines._runs == {}


# ----- Ende, während Home Assistant startet -----


async def finish_at_start(hass: HomeAssistant, machine: Appliance, freezer, clock: Clock) -> None:
    """Läuft beim Herunterfahren noch und ist beim ersten Blick nach dem Start fertig."""
    await machine.run(5)
    assert await hass.config_entries.async_unload(machine.entry.entry_id)
    clock.waiting.clear()
    freezer.tick(300)
    machine.notes.insert(0, {"date": dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "message": "Programm 60°C beendet"})
    machine.program, machine.end = "standby", None
    hass.set_state(CoreState.not_running)
    assert await hass.config_entries.async_setup(machine.entry.entry_id)
    await hass.async_block_till_done()


async def started(hass: HomeAssistant) -> None:
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()


async def ticks(hass: HomeAssistant, freezer, clock: Clock, seconds: int) -> None:
    for _ in range(seconds // 30):
        await clock.go(hass, freezer, 0.5)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=False)


@pytest.mark.parametrize("home", [True, False])
@pytest.mark.parametrize("again", [False, True])
async def test_end_while_starting(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, home: bool, again: bool) -> None:
    """Personen und Melder kommen erst mit dem Start: die Bedingung gilt erst danach, auch nach einem zweiten Neustart."""
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": washer.id, "event": "done", "conditions": [{"type": "home"}], "steps": [LAMP]}), settings.rev)
    await finish_at_start(hass, washer, freezer, clock)
    if again:
        await restart(hass, washer, freezer, clock, starting=True)
    await ticks(hass, freezer, clock, 120)
    assert not washer.lamp
    await started(hass)
    hass.states.async_set("person.ben", "home" if home else "not_home")
    await ticks(hass, freezer, clock, 30)
    assert not washer.lamp
    await ticks(hass, freezer, clock, 60)
    assert len(washer.lamp) == (1 if home else 0)
    await ticks(hass, freezer, clock, 300)
    assert len(washer.lamp) == (1 if home else 0) and hass.data[DATA_MANAGER].routines._runs == {}


async def test_unloaded_before_the_start_is_over(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": washer.id, "event": "done", "steps": [LAMP]}), settings.rev)
    await finish_at_start(hass, washer, freezer, clock)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    await started(hass)
    await ticks(hass, freezer, clock, 180)
    assert not washer.lamp


async def test_general_message_waits_for_the_start(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Die Telefone melden sich erst während des Starts an: eine sofortige Meldung ginge verloren."""
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"push": True, "recipients": ["notify.ben"], "remind": True, "remind_minutes": 1, "remind_times": 1}))
    await finish_at_start(hass, washer, freezer, clock)
    washer.sent.clear()
    await ticks(hass, freezer, clock, 180)
    assert not washer.sent
    await started(hass)
    await ticks(hass, freezer, clock, 30)
    assert not washer.sent
    await ticks(hass, freezer, clock, 120)
    assert [call["message"].partition(" ")[0] for call in washer.sent] == ["Die", "Wartet"]


async def test_reminder_counts_from_the_delayed_message(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Dauert der Start länger als der Abstand, ersetzte die Erinnerung die Meldung nach Sekunden."""
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"push": True, "recipients": ["notify.ben"], "remind": True, "remind_minutes": 3, "remind_times": 1}))
    await finish_at_start(hass, washer, freezer, clock)
    washer.sent.clear()
    await ticks(hass, freezer, clock, 180)
    await started(hass)
    await ticks(hass, freezer, clock, 180)
    assert [call["message"].partition(" ")[0] for call in washer.sent] == ["Die"]
    await ticks(hass, freezer, clock, 120)
    assert [call["message"].partition(" ")[0] for call in washer.sent] == ["Die", "Wartet"]


async def test_quiet_hours_begin_while_waiting(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    now = dt_util.now()
    quiet = {"quiet": True, "quiet_from": (now + timedelta(minutes=12)).strftime("%H:%M"), "quiet_to": (now + timedelta(minutes=30)).strftime("%H:%M")}
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"push": True, "recipients": ["notify.ben"], **quiet}))
    await finish_at_start(hass, washer, freezer, clock)
    washer.sent.clear()
    await ticks(hass, freezer, clock, 600)
    await started(hass)
    await ticks(hass, freezer, clock, 300)
    assert not washer.sent
    await ticks(hass, freezer, clock, 1200)
    assert len(washer.sent) == 1


@pytest.mark.parametrize("how", ["pausiert", "ausgeschaltet"])
async def test_stopped_and_back_before_the_start_is_over(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock, how: str) -> None:
    await begin(hass, washer, freezer, clock, [LAMP, WAIT, SCENE])
    await restart(hass, washer, freezer, clock, starting=True)
    settings = hass.data[DATA_MANAGER].settings
    await stop(hass, washer, how)
    if how == "pausiert":
        await settings.async_save_device(washer.id, DEVICE({}))
    else:
        await settings.async_save_routine(ROUTINE({**settings.routines[0], "enabled": True}), settings.rev)
    await started(hass)
    await clock.go(hass, freezer, 30)
    assert not washer.scene


async def test_reload_waits_for_nothing(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    await restart(hass, washer, freezer, clock)
    await begin(hass, washer, freezer, clock, [LAMP], conditions=[{"type": "time", "from": "00:00", "to": "23:59"}])
    assert len(washer.lamp) == 1


async def test_visit_before_a_restart_counts_without_a_running_routine(hass: HomeAssistant, washer: Appliance, freezer, clock: Clock) -> None:
    """Beim Neustart lief kein Ablauf. Trotzdem war vor zehn Minuten jemand da, als die Wäsche fertig wird."""
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": "Test", "device_id": washer.id, "event": "done", "conditions": [{**QUIET, "minutes": 30}], "steps": [LAMP]}), settings.rev)
    await washer.run(8)
    for state in ("on", "off"):
        hass.states.async_set(MOTION, state, {"device_class": "motion"})
    await clock.go(hass, freezer, 2)
    await restart(hass, washer, freezer, clock)
    await clock.go(hass, freezer, 5)
    await washer.note()
    await washer.standby()
    await clock.go(hass, freezer, 2)
    assert washer.cycle["phase"] == "done" and not washer.lamp

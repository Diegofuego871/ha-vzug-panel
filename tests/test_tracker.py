"""Laufverfolgung: wann gilt eine Maschine als gestartet und fertig, und wann nicht."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.devices import guess_kind
from custom_components.vzug_panel.tracker import usage

from .common import Appliance, advance


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    machine = Appliance(hass)
    await setup()
    machine.events = []
    hass.data[DATA_MANAGER].tracker.async_listen(lambda event, m, c: event not in ("tick", "notes", "noted") and machine.events.append(event))
    await machine.note("Programm 30°C Ecoprogramm beendet - Energie: 0,3kWh, Wasser: 8ℓ.")
    await machine.standby()
    return machine


async def test_whole_run_with_note(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    assert washer.cycle["phase"] == "idle" and washer.events == []
    await washer.run(60)
    assert washer.cycle["phase"] == "running" and washer.cycle["program"] == "40°C Buntwäsche"
    await advance(hass, freezer, 3300)
    # Das gemeldete Ende kommt zu früh: ohne Restzeit läuft die Maschine weiter
    await washer.set(program_end=None)
    await advance(hass, freezer, 600)
    assert washer.events == ["start"]
    await washer.note()
    assert washer.events == ["start", "done"]
    assert (washer.cycle["energy"], washer.cycle["water"]) == ("0.4", "102")
    await washer.standby()
    await advance(hass, freezer, 600)
    assert washer.events == ["start", "done"] and washer.cycle["phase"] == "done"


async def test_crease_then_note_reports_once(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(1)
    await advance(hass, freezer, 60)
    await washer.set(status="Auflockern")
    assert washer.cycle["phase"] == "crease"
    await washer.note()
    # Restzeit während des Knitterschutzes ist kein neuer Lauf
    await washer.set(program_end=dt_util.utcnow() + timedelta(minutes=30))
    await washer.set(status=None)
    assert washer.events == ["start", "done"] and washer.cycle["phase"] == "done"


async def test_crease_end_note(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await advance(hass, freezer, 60)
    await washer.note("Knitterschutz endet in 5 Minuten - bitte entnehmen Sie die Wäsche!")
    assert washer.events == ["crease"]


async def test_same_text_twice_is_two_runs(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    for _ in range(2):
        await washer.run(30)
        await advance(hass, freezer, 1800)
        await washer.note()
        await washer.standby()
    assert washer.events == ["start", "done"] * 2


async def test_standby_is_the_fallback(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(10)
    await advance(hass, freezer, 600)
    await washer.standby()
    await advance(hass, freezer, 60)
    assert washer.events == ["start"]
    await advance(hass, freezer, 120)
    assert washer.events == ["start", "done"]


async def test_short_standby_is_no_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(10)
    await washer.set(program="standby")
    await advance(hass, freezer, 30)
    await washer.set(program="40°C Buntwäsche")
    await advance(hass, freezer, 300)
    assert washer.events == ["start"]


async def test_aborted_program_is_not_done(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(90)
    await washer.standby()
    await advance(hass, freezer, 180)
    assert washer.events == ["start", "aborted"] and washer.cycle["phase"] == "idle"


async def test_active_alone_is_no_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Fehlende Daten ergeben "active"."""
    for program in ("active", "standby") * 3:
        await washer.set(program=program)
        await advance(hass, freezer, 30)
    assert washer.events == []


@pytest.mark.parametrize("gone", ["unavailable", "unknown"])
async def test_unreachable_says_nothing(hass: HomeAssistant, washer: Appliance, freezer, gone: str) -> None:
    await washer.run(30)
    await washer.set(program=gone, program_end=gone, status=gone)
    await advance(hass, freezer, 1800)
    assert washer.events == ["start"] and washer.cycle["phase"] == "running"
    # Das Ende geschah währenddessen und wird einmal gemeldet
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 300)
    assert washer.events == ["start", "done"]


async def test_wall_switch_after_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(10)
    await washer.set(program="unavailable", program_end="unavailable")
    await advance(hass, freezer, 6 * 3600 + 1200)
    assert washer.events == ["start", "aborted"] and washer.cycle["phase"] == "idle"


async def test_restart(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    async def reload() -> None:
        assert await hass.config_entries.async_reload(washer.entry.entry_id)
        await hass.async_block_till_done()
        hass.data[DATA_MANAGER].tracker.async_listen(lambda event, m, c: event not in ("tick", "notes", "noted") and washer.events.append(event))

    await washer.run(30)
    start = washer.cycle["start"]
    await reload()
    assert washer.cycle["start"] == start
    await advance(hass, freezer, 1800)
    await washer.note()
    await reload()
    await washer.standby()
    await advance(hass, freezer, 300)
    assert washer.events == ["start", "done"]


async def test_old_end_is_not_reported(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(30)
    await washer.set(program="unavailable", program_end="unavailable")
    await advance(hass, freezer, 3 * 3600)
    await washer.set(last_notification=("Programm 40°C Buntwäsche beendet", dt_util.utcnow() - timedelta(hours=2)))
    assert washer.events == ["start", "ended"] and washer.cycle["phase"] == "done"


async def test_acknowledge(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    tracker = hass.data[DATA_MANAGER].tracker
    assert tracker.async_acknowledge(washer.id) is False
    await washer.run(1)
    await washer.set(status="Auflockern")
    assert tracker.async_acknowledge(washer.id) is True
    await washer.set(status="Auflockern 2")
    assert washer.cycle["phase"] == "idle"


async def test_removed_device_is_forgotten(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(30)
    dr.async_get(hass).async_update_device(washer.id, disabled_by=dr.DeviceEntryDisabler.USER)
    await advance(hass, freezer, 5)
    assert hass.data[DATA_MANAGER].tracker.cycles == {}


async def test_one_broken_machine_does_not_stop_the_others(hass: HomeAssistant, washer: Appliance, freezer, monkeypatch) -> None:
    other = Appliance(hass, "Tumbler", "AdoraDry V6000")
    await other.setup()
    await advance(hass, freezer, 10)
    tracker = hass.data[DATA_MANAGER].tracker
    real = tracker._evaluate

    def broken(key, machine, cycle):
        if key == washer.id:
            raise TypeError("None")
        real(key, machine, cycle)

    monkeypatch.setattr(tracker, "_evaluate", broken)
    await other.standby()
    await washer.run()
    await other.run()
    assert other.cycle["phase"] == "running"


async def test_state_active_after_the_note_is_no_new_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.set(state="active")
    await washer.run(1)
    await advance(hass, freezer, 60)
    await washer.set(program_end=None)
    await washer.note()
    await advance(hass, freezer, 60)
    await washer.set(state="idle")
    await washer.standby()
    assert washer.events == ["start", "done"]


async def test_delayed_start_is_no_run_yet(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.set(state="timed")
    await washer.run(300)
    assert washer.events == []
    await washer.set(state="active")
    assert washer.events == ["start"]


async def test_stale_idle_does_not_hide_a_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.set(state="idle")
    await washer.run(60)
    assert washer.events == ["start"]


async def test_door_opened_right_after_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Nach dem Ende kann "active" noch dastehen."""
    await washer.set(state="active")
    await washer.run(1)
    await advance(hass, freezer, 60)
    await washer.note()
    await washer.standby()
    await washer.set(program="active")
    await advance(hass, freezer, 60)
    await washer.standby()
    await advance(hass, freezer, 300)
    assert washer.events == ["start", "done"]


def test_usage_and_kind() -> None:
    assert usage("Programm Party beendet – Energie: <0,1 kWh, Wasser: 0 l") == {"energy": "<0.1", "water": "0"}
    assert usage("Programm Korb beendet. - Energie:  0,4 kWh.") == {"energy": "0.4", "water": None}
    names = {"Adora TSLQ WP": "dry", "AdoraDry V4000": "dry", "Adora SLQ": "wash", "AdoraWash V2000": "wash", "AdoraDish V6000": "dish", "CombairSteamer V6000 76C": "other", "CombiSteam MSLQ": "other", "CombiSteam XSL": "other", "CombiCooler V4000": "other"}
    assert {name: guess_kind(name, "") for name in names} == names


async def test_only_own_registry_changes_count(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Fremde Geräte ändern sich oft: das Panel hört davon nichts. Name und Bereich der eigenen kommen weiterhin an."""
    manager, heard = hass.data[DATA_MANAGER], []
    registry, areas = dr.async_get(hass), ar.async_get(hass)
    other = MockConfigEntry(domain="fremd")
    other.add_to_hass(hass)

    async def settle() -> int:
        await hass.async_block_till_done()
        freezer.tick(3)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        count = len(heard)
        heard.clear()
        return count

    await settle()
    manager.async_subscribe(heard.append)
    heard.clear()
    registry.async_get_or_create(config_entry_id=other.entry_id, identifiers={("fremd", "1")}, name="Fremd")
    assert await settle() == 0
    area = areas.async_create("Keller")
    registry.async_update_device(washer.id, area_id=area.id, name_by_user="Neu")
    assert await settle() and [manager.snapshot()["devices"][0][key] for key in ("area", "name")] == ["Keller", "Neu"]
    areas.async_update(area.id, name="Waschküche")
    assert await settle() and manager.snapshot()["devices"][0]["area"] == "Waschküche"
    registry.async_update_device(washer.id, disabled_by=dr.DeviceEntryDisabler.USER)
    assert await settle() and not manager.snapshot()["devices"]

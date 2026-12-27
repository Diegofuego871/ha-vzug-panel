"""Laufverfolgung: wann gilt eine Maschine als gestartet und fertig, und wann nicht."""

from __future__ import annotations

from datetime import timedelta

import httpx2
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.devices import guess_kind
from custom_components.vzug_panel.tracker import usage

from .common import Appliance, advance

DONE = "Programm 40°C Buntwäsche beendet – Energie: 0,4kWh, Wasser: 102ℓ"
RINSE_AID = "Glanzmittel nachfüllen!"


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


def tell(machine: Appliance, *texts: str, apart: int = 19) -> None:
    """Mehrere Meldungen vor der nächsten Abfrage, die letzte ist die neuste."""
    for i, text in enumerate(texts):
        at = dt_util.utcnow() - timedelta(seconds=apart * (len(texts) - 1 - i))
        machine.notes.insert(0, {"date": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "message": text})


def runs(hass: HomeAssistant, machine: Appliance) -> list[tuple[str | None, bool, str | None]]:
    return [(e["program"], e["start"] is not None, e["energy"]) for e in hass.data[DATA_MANAGER].log.entries(machine.id)][1:]


async def test_another_note_right_after_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Aufzeichnung einer AdoraDish V6000: 19 Sekunden nach dem Ende verlangt sie Glanzmittel. Eine Abfrage sieht beide Meldungen."""
    await washer.run(10)
    await advance(hass, freezer, 600)
    tell(washer, DONE, RINSE_AID)
    await washer.set(program_end=None)
    assert washer.events == ["start", "done"] and (washer.cycle["noted"], washer.cycle["energy"]) == (True, "0.4")
    await washer.standby()
    await advance(hass, freezer, 900)
    assert washer.events == ["start", "done"] and runs(hass, washer) == [("40°C Buntwäsche", True, "0.4")]


@pytest.mark.parametrize("restart", [False, True])
async def test_another_note_while_away(hass: HomeAssistant, washer: Appliance, freezer, restart: bool) -> None:
    await washer.run(10)
    await advance(hass, freezer, 300)
    if restart:
        await hass.config_entries.async_unload(washer.entry.entry_id)
    else:
        await washer.set(program="unavailable")
    freezer.tick(600)
    tell(washer, DONE, RINSE_AID)
    washer.reachable, washer.program, washer.end = True, "standby", None
    if restart:
        await washer.setup()
        hass.data[DATA_MANAGER].tracker.async_listen(lambda event, m, c: event not in ("tick", "notes", "noted") and washer.events.append(event))
    else:
        await washer.poll()
    await advance(hass, freezer, 900)
    assert washer.cycle["phase"] == "done" and washer.cycle["noted"] and runs(hass, washer) == [("40°C Buntwäsche", True, "0.4")]
    assert washer.events == (["start"] if restart else ["start", "done"])


async def test_crease_end_followed_by_another_note(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await advance(hass, freezer, 60)
    tell(washer, "Knitterschutz endet in 5 Minuten - bitte entnehmen Sie die Wäsche!", "Bitte Flusensieb reinigen")
    await washer.poll()
    assert washer.events == ["crease"]


async def test_two_crease_ends_while_away_are_reported_once(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await advance(hass, freezer, 60)
    await washer.set(program="unavailable")
    freezer.tick(1800)
    tell(washer, "Knitterschutz endet in 5 Minuten", "Knitterschutz endet in 5 Minuten", RINSE_AID, apart=400)
    await washer.standby()
    assert washer.events == ["crease"]


async def test_two_ends_while_away_are_reported_once(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Gemeldet wird das letzte. Das andere trägt das Protokoll nach."""
    await washer.run(10)
    await advance(hass, freezer, 300)
    await washer.set(program="unavailable")
    freezer.tick(1800)
    tell(washer, DONE, "Knitterschutz endet in 5 Minuten", "Programm Schleudern beendet", RINSE_AID, apart=400)
    await washer.standby()
    await advance(hass, freezer, 900)
    assert washer.events == ["start", "done"] and washer.cycle["program"] == "Schleudern"
    assert runs(hass, washer) == [("40°C Buntwäsche", True, "0.4"), ("Schleudern", False, None)]


async def test_first_notes_ever(hass: HomeAssistant, freezer, setup) -> None:
    """Ein neues Gerät hat noch nichts gemeldet: auch dann zählt das Ende, wenn gleich noch etwas folgt."""
    machine = Appliance(hass)
    await setup()
    await machine.run(10)
    await advance(hass, freezer, 600)
    tell(machine, DONE, RINSE_AID)
    await machine.set(program_end=None)
    assert machine.cycle["phase"] == "done" and machine.cycle["noted"]


async def test_old_notes_of_a_new_appliance_say_nothing(hass: HomeAssistant, freezer, setup) -> None:
    machine = Appliance(hass)
    tell(machine, "Knitterschutz endet in 5 Minuten", DONE, RINSE_AID)
    seen: list[str] = []
    await setup()
    hass.data[DATA_MANAGER].tracker.async_listen(lambda event, m, c: seen.append(event))
    await machine.poll(2)
    assert machine.cycle["phase"] == "idle" and "done" not in seen


BROKEN = httpx2.Response(500)


async def test_missed_answer_is_no_start(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Bei fünf Stunden Aufschub fragt die Integration rund 600-mal: eine misslungene Antwort heisst nicht, dass es läuft."""
    await washer.set(state="timed")
    await washer.run(300)
    for _ in range(3):
        washer.answers["hh getProgram"] = BROKEN
        await washer.poll(2)
        assert washer.appliance.data.state == "timed" and washer.events == []
        del washer.answers["hh getProgram"]
        await washer.poll()
    await washer.set(state="active")
    assert washer.events == ["start"]


async def test_long_disturbance_before_the_announced_start(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Vor dem angesagten Beginn kann es nicht laufen. Danach gilt die Restzeit, auch wenn das Gerät nichts zum Programm sagt."""
    washer.programs = {50: {"id": 50, "name": "Eco"}}
    washer.selected = {"id": 50, "name": "Eco", "status": "timed", "starttime": {"act": 3600}}
    await washer.run(120)
    starts = washer.appliance.data.starts
    washer.answers["hh getProgram"] = BROKEN
    await advance(hass, freezer, 3300)
    assert washer.events == [] and (washer.appliance.data.state, washer.appliance.data.starts) == ("timed", starts)
    await advance(hass, freezer, 420)
    assert washer.events == ["start"]


async def test_missed_answer_right_after_choosing(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Vorher schlief das Gerät: über das Programm ist noch nichts bekannt."""
    washer.answers["hh getProgram"] = BROKEN
    washer.state = "timed"
    await washer.run(300)
    assert washer.events == [] and washer.cycle["phase"] == "idle"
    del washer.answers["hh getProgram"]
    await washer.poll()
    assert washer.events == [] and washer.appliance.data.state == "timed"


async def test_missed_answer_after_a_restart(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Der Lauf begann, während Home Assistant weg war. Der Beginn bleibt unbekannt, und es kommt kein "gestartet"."""
    await hass.config_entries.async_unload(washer.entry.entry_id)
    washer.program, washer.end, washer.state = "40°C Buntwäsche", dt_util.utcnow() + timedelta(minutes=50), "active"
    washer.answers["hh getProgram"] = BROKEN
    await washer.setup()
    hass.data[DATA_MANAGER].tracker.async_listen(lambda event, m, c: event not in ("tick", "notes", "noted") and washer.events.append(event))
    assert washer.cycle["phase"] == "idle"
    del washer.answers["hh getProgram"]
    await washer.poll()
    assert washer.events == ["resume"] and washer.cycle["start_known"] is False


async def test_run_without_any_program_state(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Ein Gerät, das nie sagt, was mit dem Programm ist: dann gilt die Restzeit allein."""
    washer.answers["hh getProgram"] = BROKEN
    await washer.run(60)
    await washer.poll(2)
    assert washer.events == ["start"]


async def test_program_state_comes_back(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Auch nach vielen Fehlern hintereinander fragt die Integration wieder, aber nicht bei jeder Abfrage."""
    await washer.set(state="active")
    await washer.run(120)
    washer.answers["hh getProgram"] = BROKEN
    await washer.poll(3)
    assert washer.appliance.data.state is None
    washer.calls.clear()
    await advance(hass, freezer, 240)
    assert "ai getDeviceStatus" in washer.calls and "hh getProgram" not in washer.calls
    del washer.answers["hh getProgram"]
    await advance(hass, freezer, 120)
    assert washer.appliance.data.state == "active" and washer.events == ["start"]


@pytest.mark.parametrize("answer", [500, 404])
async def test_program_state_is_asked_again_after_an_outage(hass: HomeAssistant, washer: Appliance, freezer, answer: int) -> None:
    """Gleich nach dem Einschalten ist das Gerät vielleicht noch nicht bereit."""
    washer.answers["hh getProgram"] = httpx2.Response(answer)
    await washer.set(program="active")
    await washer.poll(3)
    washer.calls.clear()
    await washer.poll()
    assert "hh getProgram" not in washer.calls
    await washer.set(program="unavailable")
    del washer.answers["hh getProgram"]
    await washer.set(program="active", state="selected")
    assert washer.appliance.data.state == "selected"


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

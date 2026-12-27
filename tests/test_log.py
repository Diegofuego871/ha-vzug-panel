"""Protokoll der Läufe: was darin steht, wann ergänzt und wann gelöscht wird."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER

from .common import Appliance, advance


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    machine = Appliance(hass)
    await setup()
    await machine.standby()
    return machine


def entries(hass: HomeAssistant, machine: Appliance) -> list[dict[str, Any]]:
    return hass.data[DATA_MANAGER].log.entries(machine.id)


def short(entry: dict[str, Any]) -> tuple:
    return entry["result"], entry["program"], entry["energy"], entry["water"]


async def test_whole_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.note("Programm Alt beendet – Energie: 9kWh")
    before = len(entries(hass, washer))
    await washer.run(60)
    await advance(hass, freezer, 3600)
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 600)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    assert len(entries(hass, washer)) == before + 1
    entry = entries(hass, washer)[-1]
    assert short(entry) == ("done", "40°C Buntwäsche", "0.4", "102")
    start, finished, emptied = (dt_util.parse_datetime(entry[key]) for key in ("start", "finished", "emptied"))
    assert timedelta(minutes=59) < finished - start < timedelta(minutes=63) and timedelta(minutes=9) < emptied - finished < timedelta(minutes=12)


async def test_usage_arrives_after_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Der Knitterschutz verrät das Ende vor der Meldung: kein Verbrauch des vorigen Programms, der richtige kommt nach."""
    await washer.note("Programm Alt beendet – Energie: 9kWh")
    await washer.run(10)
    await advance(hass, freezer, 600)
    await washer.set(status="Auflockern")
    assert short(entries(hass, washer)[-1]) == ("done", "40°C Buntwäsche", None, None)
    await washer.note()
    await washer.poll()
    assert short(entries(hass, washer)[-1]) == ("done", "40°C Buntwäsche", "0.4", "102")
    assert [entry["program"] for entry in entries(hass, washer)].count("40°C Buntwäsche") == 1


async def test_aborted_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.run(60)
    await advance(hass, freezer, 300)
    await washer.standby()
    await advance(hass, freezer, 600)
    assert short(entries(hass, washer)[-1]) == ("aborted", "40°C Buntwäsche", None, None)


async def test_run_while_home_assistant_was_away(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Nur die Meldung der Maschine ist bekannt: Beginn und Dauer bleiben leer statt erfunden."""
    await washer.note("Programm Alt beendet – Energie: 9kWh")
    await hass.config_entries.async_unload(washer.entry.entry_id)
    freezer.tick(3 * 3600)
    text = "Programm 40°C Buntwäsche beendet – Energie: 0,4kWh, Wasser: 102ℓ"
    washer.notes.insert(0, {"date": dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "message": text})
    freezer.tick(3 * 3600)
    await hass.config_entries.async_setup(washer.entry.entry_id)
    await hass.async_block_till_done()
    entry = entries(hass, washer)[-1]
    assert short(entry) == ("done", "40°C Buntwäsche", "0.4", "102") and entry["start"] is None
    assert dt_util.utcnow() - dt_util.parse_datetime(entry["finished"]) > timedelta(hours=2)


def told(machine: Appliance, at: datetime, program: str) -> None:
    """Die Maschine beendet ein Programm, ohne dass Home Assistant es gleich erfährt."""
    machine.notes.insert(0, {"date": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "message": f"Programm {program} beendet – Energie: 0,4kWh, Wasser: 102ℓ"})


def times(entry: dict[str, Any]) -> tuple:
    return entry["program"], *(entry[key] and dt_util.parse_datetime(entry[key]).strftime("%H:%M") for key in ("start", "finished"))


async def test_out_of_reach_until_long_after_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Wandschalter vor dem Ende: zuerst abgebrochen am angesagten Ende, mit der Meldung der Maschine wird derselbe Eintrag richtig."""
    await washer.run(60)
    await advance(hass, freezer, 3000)
    await washer.set(program="unavailable")
    await advance(hass, freezer, 7 * 3600)
    assert [(entry["result"], *times(entry)) for entry in entries(hass, washer)] == [("aborted", "40°C Buntwäsche", "08:00", "09:00")]
    told(washer, dt_util.parse_datetime("2026-12-23T09:05:00+00:00"), "40°C Buntwäsche")
    told(washer, dt_util.parse_datetime("2026-12-23T12:00:00+00:00"), "Später")
    await washer.standby()
    await advance(hass, freezer, 300)
    assert [(entry["result"], *times(entry)) for entry in entries(hass, washer)] == [("done", "40°C Buntwäsche", "08:00", "09:05"), ("done", "Später", None, "12:00")]
    assert short(entries(hass, washer)[0]) == ("done", "40°C Buntwäsche", "0.4", "102")


async def test_begin_not_seen(hass: HomeAssistant, freezer, setup) -> None:
    """Das Programm lief schon, als Home Assistant startete oder die Maschine wieder erreichbar wurde: keine Dauer statt einer zu kurzen."""
    freezer.move_to("2026-12-23T08:00:00+00:00")
    machine = Appliance(hass)
    machine.program, machine.end = "40°C Buntwäsche", dt_util.utcnow() + timedelta(minutes=10)
    await setup()
    await advance(hass, freezer, 600)
    await machine.note()
    await machine.standby()
    await machine.set(program="unavailable")
    await advance(hass, freezer, 3600)
    await machine.run(10)
    await advance(hass, freezer, 600)
    await machine.note()
    assert [times(entry) for entry in entries(hass, machine)] == [("40°C Buntwäsche", None, "08:10"), ("40°C Buntwäsche", None, "09:20")]


async def test_begin_belongs_to_the_first_of_two_runs(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.note("Programm Alt beendet")
    await washer.run(60)
    await advance(hass, freezer, 300)
    await washer.set(program="unavailable")
    freezer.tick(5 * 3600)
    told(washer, dt_util.parse_datetime("2026-12-23T09:00:00+00:00"), "Eins")
    told(washer, dt_util.parse_datetime("2026-12-23T12:55:00+00:00"), "Zwei")
    await washer.standby()
    assert [times(entry) for entry in entries(hass, washer)] == [("Alt", None, "08:00"), ("Eins", "08:00", "09:00"), ("Zwei", None, "12:55")]


async def test_begin_of_an_older_run_is_not_reused(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Wie nach dem Update von 0.3.0: das Protokoll kennt den Beginn des vorigen Laufs nicht, der Lauf selbst schon."""
    await test_whole_run(hass, washer, freezer)
    entries(hass, washer).clear()
    await advance(hass, freezer, 7200)
    told(washer, dt_util.utcnow(), "Kurz")
    await washer.poll()
    assert (entries(hass, washer)[-1]["program"], entries(hass, washer)[-1]["start"]) == ("Kurz", None)


async def test_late_message(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Die Meldung kommt lange nach dem Knitterschutz: ein Lauf, einmal gezählt. Auch nach einem Neustart."""
    await washer.note("Programm Alt beendet")
    await washer.run(10)
    await advance(hass, freezer, 600)
    await washer.set(status="Auflockern")
    await advance(hass, freezer, 1200)
    await washer.note()
    await washer.poll()
    await hass.config_entries.async_reload(washer.entry.entry_id)
    await hass.async_block_till_done()
    assert [short(entry) for entry in entries(hass, washer)] == [("done", "Alt", None, None), ("done", "40°C Buntwäsche", "0.4", "102")]


async def test_unloaded_before_the_message(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.note("Programm Alt beendet")
    await washer.run(10)
    await advance(hass, freezer, 600)
    await washer.set(status="Auflockern")
    tracker, seen = hass.data[DATA_MANAGER].tracker, []
    tracker.async_acknowledge(washer.id)
    tracker.async_listen(lambda event, machine, cycle: seen.append(event))
    await advance(hass, freezer, 60)
    await washer.note()
    await washer.standby()
    entry = entries(hass, washer)[-1]
    assert len(entries(hass, washer)) == 2 and short(entry) == ("done", "40°C Buntwäsche", "0.4", "102") and entry["start"] and entry["emptied"]
    # Auch keine zweite Fertig-Meldung für schon ausgeräumte Wäsche
    assert "done" not in seen and washer.cycle["phase"] == "idle"


async def test_two_short_runs_while_away(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await hass.config_entries.async_unload(washer.entry.entry_id)
    told(washer, dt_util.parse_datetime("2026-12-23T10:00:00+00:00"), "40°C Buntwäsche")
    told(washer, dt_util.parse_datetime("2026-12-23T10:12:00+00:00"), "Schleudern")
    freezer.move_to("2026-12-23T13:00:00+00:00")
    await hass.config_entries.async_setup(washer.entry.entry_id)
    await hass.async_block_till_done()
    assert [times(entry) for entry in entries(hass, washer)] == [("40°C Buntwäsche", None, "10:00"), ("Schleudern", None, "10:12")]


async def test_entries_of_0_4_0(hass: HomeAssistant, washer: Appliance, freezer, hass_storage) -> None:
    """Einträge ohne Zeitstempel der Meldung bleiben gültig und werden nicht noch einmal nachgetragen."""
    await washer.note("Programm Alt beendet")
    device = washer.id
    await hass.config_entries.async_unload(washer.entry.entry_id)
    for entry in hass_storage["vzug_panel.log"]["data"][device]:
        del entry["note"], entry["lost"]
    freezer.tick(3600)
    await hass.config_entries.async_setup(washer.entry.entry_id)
    await hass.async_block_till_done()
    assert [short(entry) for entry in entries(hass, washer)] == [("done", "Alt", None, None)]


async def test_kept_for_one_year(hass: HomeAssistant, washer: Appliance, freezer, hass_storage) -> None:
    await washer.run(10)
    await advance(hass, freezer, 600)
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 10)
    count = len(entries(hass, washer))
    assert count
    freezer.tick(364 * 86400)
    await advance(hass, freezer, 60)
    assert len(entries(hass, washer)) == count
    freezer.tick(2 * 86400)
    await advance(hass, freezer, 120)
    assert entries(hass, washer) == [] and "Buntwäsche" not in str(hass_storage["vzug_panel.log"]["data"])


async def test_damaged_store(hass: HomeAssistant, setup, hass_storage) -> None:
    good = {"id": "x", "start": None, "finished": dt_util.utcnow().isoformat(), "program": "gut", "energy": None, "water": None, "result": "done", "emptied": None}
    hass_storage["vzug_panel.log"] = {"version": 1, "minor_version": 1, "key": "vzug_panel.log", "data": {"a": "kaputt", "b": [good, 5, {"finished": "nie"}]}}
    await setup()
    log = hass.data[DATA_MANAGER].log
    assert log.entries("a") == [] and log.entries("b") == [{**good, "note": None, "lost": False, "emptied_by": None}]


async def test_removed_with_the_integration(hass: HomeAssistant, washer: Appliance, hass_storage) -> None:
    await washer.note("Programm Alt beendet")
    await hass.config_entries.async_unload(washer.entry.entry_id)
    for item in hass.config_entries.async_entries("vzug_panel"):
        await hass.config_entries.async_remove(item.entry_id)
    await hass.async_block_till_done()
    assert "vzug_panel.log" not in hass_storage


async def test_the_log_has_a_limit(hass: HomeAssistant, washer: Appliance, freezer, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ein defektes Gerät meldet ständig neue Programme: die ältesten Einträge fallen weg, je Gerät."""
    monkeypatch.setattr("custom_components.vzug_panel.log.LOG_MOST", 20)
    for number in range(30):
        freezer.tick(60)
        told(washer, dt_util.utcnow(), f"P{number}")
        await washer.poll()
    assert [entry["program"] for entry in entries(hass, washer)] == [f"P{number}" for number in range(10, 30)]
    await washer.poll(3)
    assert [entry["program"] for entry in entries(hass, washer)] == [f"P{number}" for number in range(10, 30)]


async def test_a_log_that_is_too_long_shrinks(hass: HomeAssistant, washer: Appliance, freezer, hass_storage, monkeypatch: pytest.MonkeyPatch) -> None:
    for number in range(8):
        freezer.tick(60)
        told(washer, dt_util.utcnow(), f"P{number}")
        await washer.poll()
    await hass.config_entries.async_unload(washer.entry.entry_id)
    monkeypatch.setattr("custom_components.vzug_panel.log.LOG_MOST", 5)
    washer.notes.clear()
    await washer.setup()
    await advance(hass, freezer, 60)
    assert [entry["program"] for entry in entries(hass, washer)] == [f"P{number}" for number in range(3, 8)]

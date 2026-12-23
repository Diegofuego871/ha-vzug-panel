"""Protokoll der Läufe: was darin steht, wann ergänzt und wann gelöscht wird."""

from __future__ import annotations

from datetime import timedelta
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
    assert log.entries("a") == [] and log.entries("b") == [good]


async def test_removed_with_the_integration(hass: HomeAssistant, washer: Appliance, hass_storage) -> None:
    await washer.note("Programm Alt beendet")
    await hass.config_entries.async_unload(washer.entry.entry_id)
    for item in hass.config_entries.async_entries("vzug_panel"):
        await hass.config_entries.async_remove(item.entry_id)
    await hass.async_block_till_done()
    assert "vzug_panel.log" not in hass_storage

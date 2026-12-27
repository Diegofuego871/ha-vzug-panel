"""Wann wurde ausgeräumt? Aus allem gelesen, was Gerät und Haus verraten, auch ohne Tipp auf "Ausgeräumt"."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER

from .common import Appliance, advance

DOOR, MOTION = "binary_sensor.tuer", "binary_sensor.bewegung"
CREASE_NOTE = "Knitterschutz endet in 5 Minuten"


@pytest.fixture
async def machines(hass: HomeAssistant, freezer, setup) -> tuple[Appliance, Appliance]:
    """Waschmaschine und Tumbler in derselben Waschküche."""
    freezer.move_to("2026-12-23T08:00:00+00:00")
    washer, dryer = Appliance(hass), Appliance(hass, "Tumbler", "AdoraDry V6000")
    await setup()
    area = ar.async_get(hass).async_create("Waschküche")
    for machine in (washer, dryer):
        dr.async_get(hass).async_update_device(machine.id, area_id=area.id)
        await machine.note("Programm Alt beendet")
        await machine.standby()
    await advance(hass, freezer, 60)
    return washer, dryer


def last(hass: HomeAssistant, machine: Appliance) -> tuple[int | None, str | None]:
    """Minuten bis zum Ausräumen und woran es erkannt wurde, für den letzten beendeten Lauf."""
    entry = hass.data[DATA_MANAGER].log.entries(machine.id)[-1]
    if entry["emptied"] is None:
        return None, entry["emptied_by"]
    return round((dt_util.parse_datetime(entry["emptied"]) - dt_util.parse_datetime(entry["finished"])).total_seconds() / 60), entry["emptied_by"]


async def wash(hass: HomeAssistant, machine: Appliance, freezer, minutes: int = 30) -> None:
    await machine.run(minutes)
    await advance(hass, freezer, minutes * 60)
    await machine.note()
    await machine.standby()


async def near(hass: HomeAssistant, machine: Appliance, *entities: str) -> None:
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_device(machine.id, {**settings.device(machine.id), "remind_unless": list(entities)})


async def test_a_tap_is_exact(hass: HomeAssistant, machines, freezer) -> None:
    washer, _ = machines
    await wash(hass, washer, freezer)
    assert last(hass, washer) == (None, None)
    await advance(hass, freezer, 420)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    assert last(hass, washer) == (7, "tap")


async def test_next_programme(hass: HomeAssistant, machines, freezer) -> None:
    """Wer die Maschine wieder füllt, hat sie vorher geleert."""
    washer, _ = machines
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 360)
    await washer.run(60)
    assert last(hass, washer) == (6, "next")


async def test_dryer_takes_the_laundry(hass: HomeAssistant, machines, freezer) -> None:
    washer, dryer = machines
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 540)
    await dryer.run(90)
    assert last(hass, washer) == (9, "dryer")
    # Der nächste Start ist jünger und ändert nichts mehr
    await advance(hass, freezer, 600)
    await washer.run(60)
    assert last(hass, washer) == (9, "dryer")


@pytest.mark.parametrize("why", ["elsewhere", "two washers", "still washing", "too late"])
async def test_dryer_that_says_nothing(hass: HomeAssistant, machines, freezer, why: str) -> None:
    washer, dryer = machines
    other = Appliance(hass, "Waschmaschine 2")
    await other.setup()
    if why == "elsewhere":
        dr.async_get(hass).async_update_device(dryer.id, area_id=ar.async_get(hass).async_create("Bad").id)
    elif why == "two washers":
        dr.async_get(hass).async_update_device(other.id, area_id=dr.async_get(hass).async_get(washer.id).area_id)
        await other.note("Programm Alt beendet")
        await wash(hass, other, freezer)
    await advance(hass, freezer, 60)
    await wash(hass, washer, freezer)
    if why == "still washing":
        await advance(hass, freezer, 120)
        await washer.run(60)
        assert last(hass, washer) == (2, "next")
        return
    await advance(hass, freezer, 13 * 3600 if why == "too late" else 300)
    await dryer.run(90)
    assert last(hass, washer) == (None, None)


async def test_switched_off_at_the_wall(hass: HomeAssistant, machines, freezer) -> None:
    washer, _ = machines
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 720)
    washer.reachable = False
    await advance(hass, freezer, 600)
    assert last(hass, washer) == (None, None)  # könnte noch ein kurzer Ausfall sein
    await advance(hass, freezer, 900)
    minutes, sign = last(hass, washer)
    assert sign == "off" and 11 <= minutes <= 13


@pytest.mark.parametrize("why", ["short", "network", "reload"])
async def test_away_for_another_reason(hass: HomeAssistant, machines, freezer, why: str) -> None:
    """Ein Ausfall des Netzes trifft alle, ein kurzer Aussetzer geht vorbei: beides heisst nicht, dass jemand da war."""
    washer, dryer = machines
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 600)
    if why == "reload":
        await hass.config_entries.async_unload(washer.entry.entry_id)
        await advance(hass, freezer, 1800)
    else:
        washer.reachable = False
        dryer.reachable = why != "network"
        await advance(hass, freezer, 420 if why == "short" else 1800)
        washer.reachable = dryer.reachable = True
        await advance(hass, freezer, 1800)
    assert last(hass, washer) == (None, None)


@pytest.mark.parametrize(("known", "announced", "sign"), [(True, False, "crease"), (True, True, None), (False, False, None)])
async def test_crease_guard_stopped_early(hass: HomeAssistant, machines, freezer, known: bool, announced: bool, sign: str | None) -> None:
    """Öffnet jemand die Tür, endet der Knitterschutz ohne seine Ankündigung. Nur wenn das Gerät sie sonst sendet, sagt ihr Fehlen etwas."""
    _, dryer = machines
    if known:
        await dryer.note(CREASE_NOTE)
    await dryer.run(30)
    await advance(hass, freezer, 1800)
    await dryer.note()
    await dryer.set(program_end=None, status="Auflockern")
    await advance(hass, freezer, 900)
    if announced:
        await dryer.note(CREASE_NOTE)
        await advance(hass, freezer, 300)
    await dryer.standby()
    await advance(hass, freezer, 10)
    minutes, found = last(hass, dryer)
    assert found == sign and (minutes is None or 14 <= minutes <= 16)


async def test_crease_guard_goes_on(hass: HomeAssistant, machines, freezer) -> None:
    """Fehlt der Status in einer einzelnen Antwort, war niemand da."""
    _, dryer = machines
    await dryer.note(CREASE_NOTE)
    await dryer.run(30)
    await advance(hass, freezer, 1800)
    await dryer.note()
    await dryer.set(program_end=None, status="Auflockern")
    await advance(hass, freezer, 10)
    await dryer.set(status=None)
    await advance(hass, freezer, 10)
    assert last(hass, dryer)[1] == "crease"
    await dryer.set(status="Auflockern")
    await advance(hass, freezer, 10)
    assert last(hass, dryer) == (None, None)


async def test_sensor_in_the_room(hass: HomeAssistant, machines, freezer) -> None:
    """Die Melder, die auch Erinnerungen beenden. Andere Zeichen vom Gerät selbst sind genauer, spätere Schranken nicht."""
    washer, _ = machines
    await near(hass, washer, MOTION)
    for entity in (MOTION, DOOR):
        hass.states.async_set(entity, "off", {"device_class": "motion"})
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 240)
    hass.states.async_set(DOOR, "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    assert last(hass, washer) == (None, None)
    hass.states.async_set(MOTION, "on", {"device_class": "motion"})
    await hass.async_block_till_done()
    assert last(hass, washer) == (4, "visit")
    await advance(hass, freezer, 300)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    assert last(hass, washer) == (9, "tap")


async def test_nobody_is_silenced(hass: HomeAssistant, machines, freezer) -> None:
    """Die Erkennung füllt nur das Protokoll: der Lauf gilt weiter als nicht ausgeräumt."""
    washer, dryer = machines
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 300)
    await dryer.run(60)
    assert last(hass, washer)[1] == "dryer" and washer.cycle["phase"] == "done"


async def test_runs_from_before_the_update(hass: HomeAssistant, machines, freezer, hass_storage: dict[str, Any]) -> None:
    """Einträge aus früheren Versionen: was aus Beginn und Ende folgt, wird nachgetragen. Ein Tipp bleibt ein Tipp."""
    washer, dryer = machines
    base = dt_util.utcnow() - timedelta(days=5)

    def run(start: int | None, end: int, emptied: int | None = None) -> dict[str, Any]:
        at = lambda minutes: None if minutes is None else (base + timedelta(minutes=minutes)).isoformat()  # noqa: E731
        return {"id": at(end), "start": at(start), "finished": at(end), "emptied": at(emptied), "program": "A", "energy": None, "water": None, "result": "done"}

    manager = hass.data[DATA_MANAGER]
    log = manager.log
    old = {washer.id: [run(0, 60), run(66, 120, 130), run(None, 300), run(400, 460), run(2000, 2060)], dryer.id: [run(310, 380)]}
    await log._store.async_save(old)
    fresh = type(log)(hass, manager.tracker)
    await fresh.async_start()
    type(manager.unloading)(manager.tracker, fresh, manager.settings, manager.notifier.kind).async_derive()
    found = [(entry["emptied"] and round((dt_util.parse_datetime(entry["emptied"]) - base).total_seconds() / 60), entry["emptied_by"]) for entry in fresh.entries(washer.id)]
    assert found == [(66, "next"), (130, None), (310, "dryer"), (None, None), (None, None)]


async def test_someone_woke_the_appliance(hass: HomeAssistant, machines, freezer) -> None:
    """Es schlief nach dem Ende und ist auf einmal wach, ohne dass wir es geweckt haben: Tür oder Taste."""
    washer, _ = machines
    await advance(hass, freezer, 2 * 3600)
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 1200)
    assert last(hass, washer) == (None, None)
    washer.program = "active"
    await advance(hass, freezer, 360)
    minutes, sign = last(hass, washer)
    assert sign == "awake" and 20 <= minutes <= 26
    # Danach schläft es wieder und wacht nochmals auf: das erste Mal gilt. Ein Tipp ist genauer
    washer.program = "standby"
    await advance(hass, freezer, 900)
    washer.program = "active"
    await advance(hass, freezer, 360)
    assert last(hass, washer) == (minutes, "awake")
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    assert last(hass, washer)[1] == "tap"


@pytest.mark.parametrize("why", ["just started", "restless", "we asked", "note"])
async def test_awake_for_another_reason(hass: HomeAssistant, machines, freezer, why: str) -> None:
    """Erst wer lange genug ruhig schlief, sagt mit dem Aufwachen etwas. Unsere eigenen Abfragen und Meldungen des Geräts wecken es auch."""
    washer, _ = machines
    if why != "just started":
        await advance(hass, freezer, 2 * 3600)
    if why == "restless":
        for _ in range(8):
            washer.program = "active"
            await advance(hass, freezer, 360)
            washer.program = "standby"
            await advance(hass, freezer, 660)
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 1200)
    washer.program = "active"
    if why == "we asked":
        await washer.appliance.client.command("hh", "getZHMode")
        await washer.poll()
    elif why == "note":
        await washer.note("Bitte Glanzmittel nachfüllen")
    await advance(hass, freezer, 360)
    assert last(hass, washer) == (None, None)


async def test_next_programme_found_running(hass: HomeAssistant, machines, freezer) -> None:
    """War das Gerät weg, folgt der Beginn aus dem angesagten Ende und der üblichen Dauer desselben Programms; ohne sie gilt der Moment, in dem wir es wieder sehen."""
    washer, _ = machines
    away = hass.data[DATA_MANAGER].tracker._away
    await wash(hass, washer, freezer, 60)
    await advance(hass, freezer, 1800)
    away.add(washer.id)
    await washer.run(50)  # seit 10 Minuten unterwegs
    assert last(hass, washer) == (20, "next")
    await advance(hass, freezer, 3000)
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 600)
    away.add(washer.id)
    await washer.set(program_end=dt_util.utcnow() + timedelta(minutes=30), program="60°C")
    assert last(hass, washer) == (10, "next")


async def test_run_that_only_the_appliance_knows(hass: HomeAssistant, machines, freezer) -> None:
    """Von einem Lauf, den nur die Maschine kennt, ist das Ende bekannt. Mit der üblichen Dauer grenzt auch er den vorigen ein."""
    washer, _ = machines
    await wash(hass, washer, freezer, 60)
    washer.reachable = False
    await advance(hass, freezer, 600)
    freezer.tick(80 * 60)
    washer.notes.insert(0, {"date": (dt_util.utcnow() - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), "message": "Programm 40°C Buntwäsche beendet"})
    washer.reachable = True
    await washer.poll()
    entries = hass.data[DATA_MANAGER].log.entries(washer.id)
    assert entries[-1]["start"] is None and entries[-2]["emptied_by"] == "next"
    minutes = (dt_util.parse_datetime(entries[-2]["emptied"]) - dt_util.parse_datetime(entries[-2]["finished"])).total_seconds() / 60
    assert 24 <= minutes <= 26


async def chosen(hass: HomeAssistant, machine: Appliance, *entities: str, **values: Any) -> None:
    """Sensoren, die wie der Tipp auf "Ausgeräumt" zählen."""
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_device(machine.id, {**settings.device(machine.id), "unloaded_by": list(entities), **values})


async def opened(hass: HomeAssistant, entity: str, kind: str = "door") -> None:
    hass.states.async_set(entity, "on", {"device_class": kind})
    await hass.async_block_till_done()


@pytest.mark.parametrize("sensor", [DOOR, MOTION])
async def test_chosen_sensor_counts_as_unloaded(hass: HomeAssistant, machines, freezer, sensor: str) -> None:
    """Einer von mehreren genügt, und es wirkt wie der Tipp. Während des Laufs zählt er nicht, die andere Maschine betrifft es nicht."""
    washer, dryer = machines
    for entity in (DOOR, MOTION):
        hass.states.async_set(entity, "off", {"device_class": "door"})
    await chosen(hass, washer, DOOR, MOTION)
    await wash(hass, dryer, freezer)
    await washer.run(30)
    await opened(hass, sensor)
    hass.states.async_set(sensor, "off", {"device_class": "door"})
    await advance(hass, freezer, 1800)
    await washer.note()
    await washer.standby()
    assert washer.cycle["phase"] == "done"
    await advance(hass, freezer, 420)
    await opened(hass, sensor)
    assert washer.cycle["phase"] == "idle" and washer.cycle["acked"] and dryer.cycle["phase"] == "done"
    assert last(hass, washer) == (7, "sensor") and last(hass, dryer) == (None, None)


async def test_chosen_sensor_beats_a_guess(hass: HomeAssistant, machines, freezer) -> None:
    """Was der Nutzer selbst gewählt hat, zählt mehr als eine Regung im Raum davor."""
    washer, _ = machines
    for entity in (DOOR, MOTION):
        hass.states.async_set(entity, "off", {"device_class": "door"})
    await near(hass, washer, MOTION)
    await chosen(hass, washer, DOOR)
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 120)
    await opened(hass, MOTION)
    assert last(hass, washer) == (2, "visit") and washer.cycle["phase"] == "done"
    await advance(hass, freezer, 180)
    await opened(hass, DOOR)
    assert last(hass, washer) == (5, "sensor")


@pytest.mark.parametrize(("early", "counts"), [(60, True), (240, False)])
async def test_opened_before_the_end_is_noticed(hass: HomeAssistant, machines, freezer, early: int, counts: bool) -> None:
    """Das Ende erfahren wir erst bei der nächsten Abfrage. Wer daneben wartet, ist schneller; wer Minuten vorher hereinkam, zählt nicht."""
    washer, _ = machines
    hass.states.async_set(DOOR, "off", {"device_class": "door"})
    await chosen(hass, washer, DOOR)
    await washer.run(30)
    await advance(hass, freezer, 1800 - early)
    ended = dt_util.utcnow() - timedelta(seconds=10)
    await opened(hass, DOOR)
    await advance(hass, freezer, early)
    await washer.set(last_notification=("Programm 40°C Buntwäsche beendet", ended if counts else dt_util.utcnow()))
    await washer.standby()
    await hass.async_block_till_done()
    assert washer.cycle["phase"] == ("idle" if counts else "done")
    assert last(hass, washer)[1] == ("sensor" if counts else None)


async def test_detection_switched_off(hass: HomeAssistant, machines, freezer) -> None:
    """Dann zählt nur noch der Tipp."""
    washer, dryer = machines
    hass.states.async_set(DOOR, "off", {"device_class": "door"})
    await chosen(hass, washer, DOOR, detect=False)
    await near(hass, washer, DOOR)
    await wash(hass, washer, freezer)
    await advance(hass, freezer, 300)
    await opened(hass, DOOR)
    await dryer.run(60)
    assert washer.cycle["phase"] == "done" and last(hass, washer) == (None, None)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    assert last(hass, washer) == (5, "tap")

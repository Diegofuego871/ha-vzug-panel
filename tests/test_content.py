"""Inhalt der Meldungen in Routinen: Bausteine, fehlende Werte, Gleichlauf mit der Vorschau im Panel, Übernahme alter Texte."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER, STORE_SETTINGS
from custom_components.vzug_panel.content import MAX_TEXT, PIECES, compose
from custom_components.vzug_panel.settings import DEVICE, ROUTINE, Settings, _renamed

from . import test_routines
from .common import Appliance
from .test_manifest import INTEGRATION
from .test_routines import finish, routine

washer = test_routines.washer


def k(key: str) -> dict[str, Any]:
    return {"key": key, "devices": ["*"]} if key == "others" else {"key": key}


VALUES = {"sentence": "Fertig.", "program": "40°C Bunt", "duration": "1:52 Std.", "energy": "0,6 kWh", "others": "Tumbler: noch 5 Min.\nHerd: läuft noch"}
CASES: list[tuple[list[Any], str]] = [
    ([k("sentence"), " ", k("program"), ", ", k("duration"), ", ", k("energy"), "."], "Fertig. 40°C Bunt, 1:52 Std., 0,6 kWh."),
    ([k("sentence"), " ", k("program"), ", ", k("duration"), "."], "Fertig. 40°C Bunt, 1:52 Std."),
    ([k("duration"), "..."], "1:52 Std...."),
    # water, time und name fehlen
    ([k("sentence"), " ", k("water"), ", ", k("energy"), "."], "Fertig. 0,6 kWh."),
    ([k("sentence"), " ", k("energy"), ", ", k("water"), "."], "Fertig. 0,6 kWh."),
    ([k("sentence"), " ", k("water"), ", ", k("time"), "."], "Fertig."),
    ([k("program"), ", ", k("water"), ", ", k("energy")], "40°C Bunt, 0,6 kWh"),
    (["Lief ", k("time"), " und brauchte ", k("water"), "."], "Lief und brauchte."),
    (["Los (", k("water"), ") geht's :) , ja"], "Los geht's :) , ja"),
    (["Hallo\n\n", k("water"), "\nWelt  zwei"], "Hallo\n\nWelt  zwei"),
    (["Zuerst\n", k("water"), ".\n", k("others")], "Zuerst\nTumbler: noch 5 Min.\nHerd: läuft noch"),
    ([k("water"), " fehlt ", k("time"), "!"], "fehlt!"),
    ([k("water")], ""),
    (["a\0b\1c ", k("water")], "abc"),
    (["<b>", k("program"), "</b> \\1 $1 {name}"], "<b>40°C Bunt</b> \\1 $1 {name}"),
]


@pytest.mark.parametrize(("content", "said"), CASES)
def test_compose(content: list[Any], said: str) -> None:
    assert compose(content, lambda piece: VALUES.get(piece["key"])) == said


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")
def test_preview_composes_the_same() -> None:
    """Die Vorschau im Panel zeigt genau, was ankommt."""
    script = "import(process.argv[1]).then(({ compose, PIECES }) => { const values = JSON.parse(process.argv[2]); console.log(JSON.stringify([PIECES, JSON.parse(process.argv[3]).map((c) => compose(c, (p) => values[p.key]))])); })"
    done = subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / "content.js").as_uri(), json.dumps(VALUES), json.dumps([content for content, _ in CASES])], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [list(PIECES), [said for _, said in CASES]]


# F: der gezogene Baustein, T: wo er losgelassen wird, sonst je ein Buchstabe pro Baustein
@pytest.mark.parametrize(("before", "after"), [
    ("S P, FT.", "S P, F."), ("S PT, F.", "S P, F."), ("S FT P", "S F P"),
    ("S TP, F.", "S F, P."), ("S F, WT.", "S W, F."), ("S P, F, WT.", "S P, W, F."), ("S TP, F, W.", "S F, P, W."), ("TS P, F.", "F, S P."),
    ("S PT.\nO F", "S P F."  "\nO"), ("S P.\nTO F", "S P.\nF O"), ("S P, T W.\nF", "S P, F, W."),
    ("S P.\nF\nT", "S P.\nF"), ("S F P.\nT", "S P.\nF"), ("S TP.\nF.", "S F P."),
    ("Hallo F, du T da", "Hallo, du F da"), ("Hallo F du T da", "Hallo du F da"), ("Hallo T(P) F", "Hallo F (P)"), ("Hallo (TP) F", "Hallo (F P)"), ("Hallo F!T", "Hallo! F"), ("T\nHallo F", "F\nHallo"),
    # Neu statt gezogen
    ("S P, TW.", "S P, F, W."), ("TP", "F P"), ("S TP, W.", "S F, P, W."), ("S TP.", "S F P."),
])
@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")
def test_dragging_a_piece_keeps_the_text_tidy(before: str, after: str) -> None:
    """Komma und Abstand gehen mit, ohne doppelte oder lose Zeichen."""
    script = """import(process.argv[1]).then(({ move }) => {
      const drawn = process.argv[2].split(/([FTSPWO](?![a-z]))/).filter(Boolean).map((part) => (part === "T" ? { here: true } : /^[FSPWO]$/.test(part) ? { key: part } : part));
      console.log(JSON.stringify(move(drawn, drawn.find((part) => part.key === "F") || { key: "F" }).map((part) => part.key || part).join("")));
    })"""
    done = subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / "content.js").as_uri(), before], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == after


def push(*content: Any, **values: Any) -> dict[str, Any]:
    return {"type": "push", "targets": ["notify.ben"], "content": list(content), **values}


def said(machine: Appliance) -> list[str]:
    return [call["message"] for call in machine.sent if call["message"] != "clear_notification"]


@pytest.mark.parametrize("content", [
    [{"key": "erfunden"}], [{"key": "program", "devices": ["*"]}], [{"key": "others", "devices": []}], [""], [5], ["x" * (MAX_TEXT + 1)], ["x" * MAX_TEXT, k("program"), "x"], [k("program")] * 61, "Text",
])
def test_damaged_content(content: Any) -> None:
    with pytest.raises(vol.Invalid):
        ROUTINE({"name": "x", "device_id": "a", "event": "done", "steps": [{"type": "push", "targets": ["notify.ben"], "content": content}]})


async def test_all_pieces_at_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Jeder Baustein mit echten Werten, 15 Minuten nach dem Ende; die Restlaufzeit nur vom gewählten Gerät."""
    machines = Appliance(hass, "Tumbler", "AdoraDry V4000"), Appliance(hass, "Geschirrspüler", "AdoraDish V6000")
    for machine in machines:
        await machine.setup()
        await machine.standby()
        await machine.run(95)
    content = [part for key in PIECES if key != "others" for part in (f"{key}=", k(key), "\n")]
    await routine(hass, washer, [push(*content, {"key": "others", "devices": [machines[1].id]})], conditions=[{"type": "after", "minutes": 15}])

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        await finish(hass, washer, freezer)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert said(washer) == ["sentence=Die Wäsche ist fertig.\nname=Waschmaschine\nprogram=40°C Buntwäsche\nduration=0:01 Std.\ntime=08:01 Uhr\nsince=15 Min.\nleft=\nenergy=0,4 kWh\nwater=102 l\nGeschirrspüler: noch 1:19 Std. (09:35)"]


async def test_values_at_the_moment_of_sending(hass: HomeAssistant, washer: Appliance, freezer, monkeypatch) -> None:
    """Jede Wiederholung rechnet neu; der Satz sagt dann "Wartet noch"."""

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)

    monkeypatch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
    step = push(k("sentence"), " Seit ", k("since"), ", ", k("energy"), ".")
    group = {"type": "group", "minutes": 45, "times": 2, "steps": [{"type": "wait", "minutes": 15}, step]}
    await routine(hass, washer, [group, {**step, "type": "remind", "minutes": 60, "times": 1}])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert said(washer) == ["Die Wäsche ist fertig. Seit 15 Min., 0,4 kWh.", *(f"Wartet noch aufs Ausräumen. Seit {since} Std., 0,4 kWh." for since in ("1:15", "2:15", "3:15"))]


async def test_before_the_end(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Beim Start ist der Verbrauch unbekannt, dafür die Restlaufzeit; fehlt alles, kommt trotzdem der Satz."""
    await routine(hass, washer, [push(k("left"), " bis ", k("time"), k("energy"), k("since")), push(k("water"), k("duration"))], event="start")
    await washer.run(42)
    await hass.async_block_till_done(wait_background_tasks=True)
    end = dt_util.as_local(dt_util.parse_datetime(washer.cycle["end"])).strftime("%H:%M")
    assert said(washer) == [f"42 Min. bis {end} Uhr", "Gestartet."]


async def test_next_run_does_not_leak_into_the_old_message(hass: HomeAssistant, washer: Appliance, freezer, monkeypatch) -> None:
    await routine(hass, washer, [{"type": "wait", "minutes": 5}, push(k("program"), k("left"), "!")])

    async def sleep(_: float) -> None:
        washer.cycle.update(program="Neues Programm", finished=None, phase="running", end="2026-12-23T23:00:00+00:00")

    monkeypatch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(said(washer)) == 1 and "Neues Programm" not in said(washer)[0]


async def test_trial_shows_every_value(hass: HomeAssistant, washer: Appliance) -> None:
    manager = hass.data[DATA_MANAGER]
    keys = [piece for piece in PIECES if piece not in ("others", "left")]
    content = [part for key in keys for part in (f"{key}=", k(key), "\n")]
    manager.routines.async_run(ROUTINE({"name": "x", "device_id": washer.id, "event": "done", "steps": [push(*content)]}), manager.tracker.machines[washer.id], washer.cycle, test=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    lines = said(washer)[0].split("\n")
    assert [line.split("=")[0] for line in lines] == keys and all(line.split("=")[1] for line in lines) and "duration=1:52 Std." in lines


@pytest.mark.parametrize(("options", "event", "content"), [
    ({}, "done", ["Bitte ausräumen"]),
    ({"others": True}, "done", ["Bitte ausräumen", "\n", {"key": "others", "devices": ["*"]}]),
    ({"others": True, "others_all": False, "others_devices": ["b"]}, "done", ["Bitte ausräumen", "\n", {"key": "others", "devices": ["b"]}]),
    ({"others": True, "others_all": False}, "done", ["Bitte ausräumen"]),
    ({"others": True}, "start", ["Bitte ausräumen"]),
])
async def test_text_of_older_versions(hass: HomeAssistant, hass_storage, options: dict[str, Any], event: str, content: list[Any]) -> None:
    """Ein fester Text aus 0.10.1 wird zum Inhalt und zeigt weiterhin die Restlaufzeit, wo sie eingeschaltet war."""
    old = {"type": "push", "targets": ["notify.ben"], "message": "Bitte ausräumen", "hours": None}
    steps = [{"type": "wait", "minutes": 5}, {**old, "message": ""}, {"type": "group", "steps": [old]}, {**old, "type": "remind"}]
    saved = {"id": "0" * 32, "name": "x", "device_id": "a", "event": event, "steps": steps}
    hass_storage[STORE_SETTINGS] = {"version": 1, "key": STORE_SETTINGS, "data": {"rev": 3, "devices": {"a": DEVICE(options)}, "routines": [saved]}}
    settings = Settings(hass)
    await settings.async_load()
    [_, empty, group, remind] = settings.routines[0]["steps"]
    assert (empty["content"], group["steps"][0]["content"], remind["content"]) == ([], content, ["Bitte ausräumen"])
    assert "message" not in json.dumps(settings.routines)
    # Nochmals geladen ändert sich nichts mehr
    await settings.async_save_routine(settings.routines[0], 3)
    again = Settings(hass)
    await again.async_load()
    assert again.routines == settings.routines


def test_new_id_of_an_appliance() -> None:
    made = ROUTINE({"name": "x", "device_id": "c", "event": "done", "steps": [{"type": "group", "steps": [push({"key": "others", "devices": ["a", "b"]})]}]})
    new = _renamed(made, "a", "z")
    assert new["steps"][0]["steps"][0]["content"] == [{"key": "others", "devices": ["z", "b"]}] and new["device_id"] == "c" and made["steps"][0]["steps"][0]["content"][0]["devices"] == ["a", "b"]
    assert _renamed(made, "c", "z")["device_id"] == "z"

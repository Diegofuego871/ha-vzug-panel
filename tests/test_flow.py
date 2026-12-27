"""Ansicht "Ablauf": plan() in flow.js sagt dieselben Zeiten voraus, zu denen routines.py wirklich etwas tut."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.settings import DEVICE

from . import test_routines
from .common import Appliance
from .test_manifest import INTEGRATION
from .test_routines import LAMP, PUSH, finish, routine

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")

washer = test_routines.washer

EVENING = {"type": "time", "from": "10:00", "to": "20:00"}
DAY = {"from": "08:00", "to": "20:00"}
MORNING = {"from": "08:00", "to": "09:15"}


def _wait(minutes: int) -> dict[str, Any]:
    return {"type": "wait", "minutes": minutes}


def _group(steps: list[dict[str, Any]], **values: Any) -> dict[str, Any]:
    return {"type": "group", "minutes": 30, "times": 3, "conditions": [], "steps": steps, **values}


def _remind(**values: Any) -> dict[str, Any]:
    return {"type": "remind", "targets": ["notify.ben"], "content": [], "minutes": 30, "times": 3, "unless": [], "hours": None, **values}


CASES: dict[str, tuple[str, list[dict[str, Any]], list[dict[str, Any]]]] = {
    "gleich": ("done", [], [PUSH, LAMP]),
    "warten": ("done", [], [PUSH, _wait(45), LAMP, _wait(5), PUSH]),
    "danach": ("done", [{"type": "after", "minutes": 20}], [PUSH, LAMP]),
    "zweimal danach zählt das längere": ("done", [{"type": "after", "minutes": 20}, {"type": "after", "minutes": 35}], [PUSH]),
    "Zeit passt nicht": ("done", [EVENING], [PUSH]),
    "Zeit passt nach dem Warten": ("done", [EVENING, {"type": "after", "minutes": 120}], [PUSH]),
    "Zeit passt nach dem Warten nicht mehr": ("done", [{"type": "time", **MORNING}, {"type": "after", "minutes": 120}], [PUSH]),
    "Schritt entfällt": ("done", [], [{**LAMP, "hours": MORNING}, _wait(120), {**LAMP, "hours": MORNING}, PUSH]),
    "Gruppe": ("done", [], [_group([PUSH, LAMP])]),
    "Gruppe mit Pause und Zeit eines Schritts": ("done", [], [_group([{**PUSH}, _wait(5), {**LAMP, "hours": MORNING}]), LAMP]),
    "Gruppe wartet auf ihre Zeit": ("done", [], [_group([LAMP], minutes=60, conditions=[{"type": "time", "from": "12:00", "to": "14:30"}])]),
    "Gruppe über 12 Stunden": ("done", [], [_group([LAMP], minutes=300, times=5), PUSH]),
    "Erinnern": ("done", [], [PUSH, _remind()]),
    "Erinnern wartet auf seine Zeit": ("done", [], [_remind(minutes=200, hours=MORNING), LAMP]),
    "Erinnern innert der Stunden": ("done", [], [_remind(minutes=240, times=2, hours=DAY), LAMP]),
    "nach dem Start": ("start", [{"type": "after", "minutes": 20}], [PUSH, _group([LAMP], times=2)]),
    "nach dem Start wird nicht erinnert": ("start", [], [_remind(), LAMP]),
    "vor dem Ende": ("soon", [], [PUSH, _group([LAMP], minutes=4), PUSH]),
}


# Die Gesamtansicht kennt Start und Ende: Ereignis, Bedingungen, Schritte, Dauer des Programms
KNOWN: dict[str, tuple[str, list[dict[str, Any]], list[dict[str, Any]], int]] = {
    "Gruppe endet mit dem Programm": ("start", [], [_group([LAMP], times=9), PUSH], 100),
    "Programm vorher zu Ende": ("start", [{"type": "after", "minutes": 45}], [LAMP], 30),
    "Programm lang genug": ("start", [{"type": "after", "minutes": 45}], [LAMP], 90),
    "bald fertig, aber frühestens nach dem Start": ("soon", [{"type": "after", "minutes": 85}], [LAMP], 90),
    "bald fertig, zu kurz": ("soon", [{"type": "after", "minutes": 95}], [LAMP], 90),
    "kürzer als der Vorlauf": ("soon", [], [LAMP, _group([PUSH], minutes=2)], 6),
}


def _node(code: str, name: str, *values: Any) -> Any:
    script = f"import(process.argv[1]).then((m) => {{ const v = process.argv.slice(2).map((x) => JSON.parse(x)); console.log(JSON.stringify({code})); }})"
    result = subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / name).as_uri(), *map(json.dumps, values)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def _plan(value: dict[str, Any], anchor: int, known: dict[str, int] | None = None) -> list[tuple[int, str]]:
    code = "m.plan(...v).rows.flatMap((r) => (r.acts || []).filter((a) => !a.skip).map((a) => [r.at, a.step.type === 'action' ? 'light' : 'push']))"
    return [tuple(item) for item in _node(code, "flow.js", value, anchor, known or {})]


@pytest.mark.parametrize("case", [*CASES, *KNOWN])
async def test_plan_matches_the_real_run(hass: HomeAssistant, washer: Appliance, freezer, case: str) -> None:
    event, conditions, steps, length = (*CASES[case], None) if case in CASES else KNOWN[case]
    manager = hass.data[DATA_MANAGER]
    began = dt_util.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    real: list[tuple[int, str]] = []

    def now() -> int:
        return round((dt_util.utcnow() - began).total_seconds() / 60)

    def note(kind: str, call: Any) -> None:
        if call.data.get("message") != "clear_notification":
            real.append((now(), kind))

    hass.services.async_register("light", "turn_on", lambda call: note("light", call))
    hass.services.async_register("notify", "ben", lambda call: note("push", call))
    end: int | None = None

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)
        cycle = manager.tracker.cycles[washer.id]
        if end is not None and now() >= end:
            cycle.update(phase="done", finished=dt_util.utcnow().isoformat())
        manager.tracker._tick(dt_util.utcnow())

    await routine(hass, washer, steps, event, conditions=conditions, minutes=10)
    saved = manager.settings.routines[0]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.routines._sleep", sleep)
        if event == "done":
            await finish(hass, washer, freezer)
            anchor = 8 * 60 + 1
        else:
            begin = anchor = now()
            if event == "soon":
                end = anchor = begin + (length or 10)
            elif length:
                end = begin + length
            await washer.run(length or (10 if event == "soon" else 600))
            # Der Takt löst "bald fertig" aus, sobald die Restzeit klein genug ist
            while event == "soon" and length and now() < begin + length - 10:
                freezer.tick(60)
                manager.tracker._tick(dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
    assert _plan(saved, anchor, {"start": begin, "end": end} if length else None) == real
    assert real or case.startswith("Zeit passt") or case in ("Programm vorher zu Ende", "bald fertig, zu kurz")


QUIET = {"quiet": True, "quiet_from": "08:00", "quiet_to": "09:30"}
REMIND = {"remind": True, "remind_minutes": 30, "remind_times": 3}
MESSAGES: dict[str, tuple[dict[str, Any], list[dict[str, Any]] | None]] = {
    "nur fertig": ({}, None),
    "aus": ({"push": False}, None),
    "Erinnerungen": (REMIND, None),
    "Ruhezeit, danach nachgeholt": ({**REMIND, **QUIET}, None),
    "Ruhezeit beginnt später": ({**REMIND, "quiet": True, "quiet_from": "08:45", "quiet_to": "12:00"}, None),
    "Ruhezeit über 12 Stunden": ({**REMIND, "quiet": True, "quiet_from": "08:00", "quiet_to": "20:30"}, None),
    "Ruhezeit den ganzen Tag": ({**REMIND, "quiet": True, "quiet_from": "08:00", "quiet_to": "08:00"}, None),
    "Erinnern bis 12 Stunden": ({**REMIND, "remind_minutes": 170, "remind_times": 9}, None),
    "Routine meldet": (REMIND, [PUSH]),
    "Routine erinnert": (REMIND, [_remind()]),
    "Routine wiederholt": (REMIND, [_group([PUSH])]),
    "Routine schaltet nur Licht": (REMIND, [LAMP]),
}


@pytest.mark.parametrize("case", MESSAGES)
async def test_messages_match_the_real_ones(hass: HomeAssistant, washer: Appliance, freezer, case: str) -> None:
    values, steps = MESSAGES[case]
    manager = hass.data[DATA_MANAGER]
    began = dt_util.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    real: list[tuple[int, str]] = []

    def note(call: Any) -> None:
        if call.data["message"] != "clear_notification":
            real.append((round((dt_util.utcnow() - began).total_seconds() / 60), call.service))

    for name in ("ben", "anna"):
        hass.services.async_register("notify", name, note)
    options = DEVICE({"push": True, "recipients": ["notify.ben", "notify.anna"], **values})
    await manager.settings.async_save_device(washer.id, options)
    if steps:
        # Eine andere Tageszeit als jetzt: die Routine entscheidet, auch wenn sie selbst gar nicht läuft
        await routine(hass, washer, steps, conditions=[{"type": "time", "from": "01:00", "to": "02:00"}])
    await finish(hass, washer, freezer)
    # Die Meldung kommt aus einem eigenen Thread: sonst läse sie unter Last schon die nächste Minute
    await hass.async_block_till_done(wait_background_tasks=True)
    for _ in range(13 * 60):
        freezer.tick(60)
        manager.tracker._tick(dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
    code = "m.messages(...v).flatMap((e) => e.targets.map((id) => [e.at, id.replace('notify.', '')]))"
    told = [tuple(item) for item in _node(code, "flow-all.js", options, manager.settings.routines, 8 * 60 + 1)]
    assert sorted(told) == sorted(real)
    assert bool(real) == (case not in ("aus", "Ruhezeit über 12 Stunden", "Ruhezeit den ganzen Tag"))

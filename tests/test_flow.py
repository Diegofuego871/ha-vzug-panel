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
    return {"type": "remind", "targets": ["notify.ben"], "message": "", "minutes": 30, "times": 3, "unless": [], "hours": None, **values}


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


def _plan(value: dict[str, Any], anchor: int) -> list[tuple[int, str]]:
    script = "import(process.argv[1]).then(({ plan }) => { const { rows } = plan(JSON.parse(process.argv[2]), Number(process.argv[3])); console.log(JSON.stringify(rows.flatMap((r) => (r.acts || []).filter((a) => !a.skip).map((a) => [r.at, a.step.type === 'action' ? 'light' : 'push'])))); })"
    result = subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / "flow.js").as_uri(), json.dumps(value), str(anchor)], capture_output=True, text=True, check=True)
    return [tuple(item) for item in json.loads(result.stdout)]


@pytest.mark.parametrize("case", CASES)
async def test_plan_matches_the_real_run(hass: HomeAssistant, washer: Appliance, freezer, case: str) -> None:
    event, conditions, steps = CASES[case]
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
            anchor = now()
            if event == "soon":
                end = anchor = anchor + 10
            await washer.run(10 if event == "soon" else 600)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert _plan(saved, anchor) == real
    assert real or case.startswith("Zeit passt")

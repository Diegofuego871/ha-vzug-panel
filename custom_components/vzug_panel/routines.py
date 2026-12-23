"""Routinen: wenn eine Maschine etwas meldet und die Bedingungen stimmen, laufen die Schritte der Reihe nach."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .calls import async_bounded_call
from .const import DOMAIN
from .devices import Machine
from .notifier import Notifier, async_send, in_window, window_end
from .settings import Settings
from .sounds import Speakers
from .texts import text
from .tracker import CREASING, DONE, RUNNING, Tracker, parse

_LOGGER = logging.getLogger(__name__)
# Eigener Name, damit Tests nur diese Pausen verkürzen
_sleep = asyncio.sleep


class Routines:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings, notifier: Notifier) -> None:
        self.hass, self.tracker, self.settings, self.notifier = hass, tracker, settings, notifier
        self.speakers = Speakers(hass)
        self._runs: dict[str, asyncio.Task[None]] = {}
        notifier.routine_targets = self.targets
        notifier.decided_by_routine = self.decided

    def targets(self, device_id: str) -> set[str]:
        return {t for r in self.settings.routines if r["device_id"] == device_id for s in r["steps"] if s["type"] in ("push", "remind") for t in s["targets"]}

    def decided(self, device_id: str, step_type: str) -> set[str]:
        """Empfänger, für die eine eingeschaltete Fertig-Routine entscheidet: ihre Bedingungen sollen gelten, also schweigt die allgemeine Meldung."""
        return {
            t for r in self.settings.routines if r["device_id"] == device_id and r["enabled"] and r["event"] == "done"
            for s in r["steps"] if s["type"] == step_type for t in s["targets"]
        }

    @callback
    def async_start(self) -> None:
        self.tracker.async_listen(self._on_event)

    async def async_stop(self) -> None:
        tasks = list(self._runs.values())
        for task in tasks:
            task.cancel()
        # Warten, damit die Lautsprecher zurückgestellt sind, bevor Home Assistant weitermacht
        if tasks:
            await asyncio.wait(tasks, timeout=15)

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if self.settings.device(machine.id)["paused"]:
            return
        for routine in self.settings.routines:
            if routine["device_id"] != machine.id or not routine["enabled"]:
                continue
            if routine["event"] == "soon":
                end = parse(cycle["end"])
                if event not in ("tick", "update", "start") or cycle["phase"] != RUNNING or end is None or routine["id"] in cycle["soon"]:
                    continue
                left = end - dt_util.utcnow()
                if not timedelta(0) < left <= timedelta(minutes=routine["minutes"]):
                    continue
                cycle["soon"].append(routine["id"])
                self.tracker.async_save()
            elif routine["event"] != event:
                continue
            if self.conditions_met(routine):
                self.async_run(routine, machine, cycle)

    def conditions_met(self, routine: dict[str, Any]) -> bool:
        for item in routine["conditions"]:
            if item["type"] == "time":
                met = in_window(dt_util.now(), item["from"], item["to"])
            elif item["type"] == "home":
                met = any(state.state == "home" for state in self.hass.states.async_all("person"))
            else:
                # Fehlt die Entität oder ist sie nicht erreichbar, gilt die Bedingung als nicht erfüllt
                state = self.hass.states.get(item["entity_id"])
                met = state is not None and state.state == item["state"]
            if not met:
                return False
        return True

    @callback
    def async_run(self, routine: dict[str, Any], machine: Machine, cycle: dict[str, Any], *, test: bool = False) -> None:
        """Ein neuer Lauf derselben Routine löst den alten ab."""
        key = routine["id"]
        if old := self._runs.get(key):
            old.cancel()
        message = text(self.hass, "test") if test else self.notifier.event_message(routine["event"], machine, cycle)
        task = self.hass.async_create_background_task(self._steps(routine, machine, message, cycle["finished"], test), f"{DOMAIN} routine")
        self._runs[key] = task
        task.add_done_callback(lambda done: self._runs.pop(key, None) if self._runs.get(key) is done else None)

    async def _steps(self, routine: dict[str, Any], machine: Machine, message: str, finished: str | None, test: bool) -> None:
        for step in routine["steps"]:
            try:
                if test and step["type"] in ("wait", "remind"):
                    continue  # beim Testen nicht minutenlang warten
                if not test and step["type"] != "remind" and not self._in_hours(step):
                    continue
                await self.async_step(step, machine, message, finished, done=routine["event"] == "done")
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("One step of a routine failed; the next one continues")

    @staticmethod
    def _in_hours(step: dict[str, Any]) -> bool:
        hours = step.get("hours")
        return hours is None or in_window(dt_util.now(), hours["from"], hours["to"])

    async def async_step(self, step: dict[str, Any], machine: Machine, message: str, finished: str | None = None, *, done: bool = False) -> bool:
        kind = step["type"]
        if kind == "push":
            message = step["message"] or message
            return await async_send(self.hass, step["targets"], self.notifier.push_payload(machine, self.notifier.with_others(machine, message) if done else message)) > 0
        if kind == "sound":
            return await self.speakers.async_play(step)
        if kind == "action":
            return await async_bounded_call(self.hass, step["entity_id"].partition(".")[0], step["service"], {"entity_id": step["entity_id"]})
        if kind == "wait":
            await _sleep(step["minutes"] * 60)
        elif kind == "remind":
            for _ in range(step["times"]):
                await _sleep(step["minutes"] * 60)
                # Ausserhalb der Stunden verfällt nichts: die Erinnerung wartet bis zu deren Beginn
                while not self._in_hours(step):
                    now = dt_util.now()
                    await _sleep(max(1, (dt_util.as_utc(window_end(now, step["hours"]["from"])) - dt_util.as_utc(now)).total_seconds()))
                cycle = self.tracker.cycles.get(machine.id)
                # Ausgeräumt oder schon der nächste Lauf: nicht mehr erinnern
                if cycle is None or cycle["phase"] not in (CREASING, DONE) or cycle["finished"] != finished:
                    break
                if set(step["unless"]) & set(cycle["seen"]):
                    break  # jemand war seither da
                await async_send(self.hass, step["targets"], self.notifier.push_payload(machine, step["message"] or text(self.hass, "remind")))
        return True

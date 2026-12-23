"""Routinen: wenn eine Maschine etwas meldet und die Bedingungen stimmen, laufen die Schritte der Reihe nach."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .calls import async_bounded_call
from .const import DOMAIN
from .devices import Machine
from .notifier import Notifier, async_send, in_window, window_end
from .settings import Settings, flat_steps
from .sounds import Speakers
from .texts import text
from .tracker import CREASING, DONE, IDLE, RUNNING, Tracker, parse
from .visits import Visits

_LOGGER = logging.getLogger(__name__)
# Eigener Name, damit Tests nur diese Pausen verkürzen
_sleep = asyncio.sleep


class Routines:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings, notifier: Notifier, visits: Visits) -> None:
        self.hass, self.tracker, self.settings, self.notifier, self.visits = hass, tracker, settings, notifier, visits
        self.speakers = Speakers(hass)
        self._runs: dict[str, asyncio.Task[None]] = {}
        notifier.routine_targets = self.targets
        notifier.decided_by_routine = self.decided

    def targets(self, device_id: str) -> set[str]:
        return {t for r in self.settings.routines if r["device_id"] == device_id for s in flat_steps(r) if s["type"] in ("push", "remind") for t in s["targets"]}

    def decided(self, device_id: str, step_type: str) -> set[str]:
        """Empfänger, für die eine eingeschaltete Fertig-Routine entscheidet: ihre Bedingungen sollen gelten, also schweigt die allgemeine Meldung."""
        routines = [r for r in self.settings.routines if r["device_id"] == device_id and r["enabled"] and r["event"] == "done"]
        found = {t for r in routines for s in flat_steps(r) if s["type"] == step_type for t in s["targets"]}
        if step_type == "remind":
            # Eine Meldung in einer Gruppe wiederholt sich und erinnert damit schon
            found |= {t for r in routines for group in r["steps"] if group["type"] == "group" for s in group["steps"] if s["type"] == "push" for t in s["targets"]}
        return found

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
            if any(item["type"] == "after" for item in routine["conditions"]) or self.conditions_met(routine["conditions"], cycle):
                self.async_run(routine, machine, cycle)

    @staticmethod
    def _since(cycle: dict[str, Any]) -> datetime:
        """Ende des Programms; solange es läuft, sein Start."""
        return parse(cycle["start"] if cycle["phase"] == RUNNING else cycle["finished"]) or dt_util.utcnow()

    async def _after(self, routine: dict[str, Any], machine: Machine, cycle: dict[str, Any], finished: str | None) -> bool:
        """Wartet bis "X Minuten danach" und prüft erst dann alle Bedingungen; False, wenn sich die Routine inzwischen erledigt hat."""
        minutes = max((item["minutes"] for item in routine["conditions"] if item["type"] == "after"), default=0)
        if not minutes:
            return True  # schon beim Ereignis geprüft
        await _sleep(max(0.0, (self._since(cycle) + timedelta(minutes=minutes) - dt_util.utcnow()).total_seconds()))
        if self._over(machine, finished) or self.settings.device(machine.id)["paused"] or not any(r["id"] == routine["id"] and r["enabled"] for r in self.settings.routines):
            return False
        return self.conditions_met(routine["conditions"], self.tracker.cycles[machine.id])

    async def _run(self, routine: dict[str, Any], machine: Machine, message: str, cycle: dict[str, Any], finished: str | None, test: bool) -> None:
        if test or await self._after(routine, machine, cycle, finished):
            await self._steps(routine, routine["steps"], machine, message, finished, test, cycle)

    def conditions_met(self, conditions: list[dict[str, Any]], cycle: dict[str, Any]) -> bool:
        now = dt_util.utcnow()
        for item in conditions:
            if item["type"] == "after":
                continue  # darauf hat _after schon gewartet
            if item["type"] == "time":
                met = in_window(dt_util.now(), item["from"], item["to"])
            elif item["type"] == "home":
                met = any(state.state == "home" for state in self.hass.states.async_all("person"))
            elif item["type"] == "quiet":
                # Ein ausgefallener Melder zählt als ruhig: lieber einmal zu viel melden als stumm bleiben
                if item["minutes"]:
                    met = not self.visits.anyone_since(item["entities"], now - timedelta(minutes=item["minutes"]))
                elif cycle["phase"] == RUNNING and (start := parse(cycle["start"])):
                    met = not self.visits.anyone_since(item["entities"], start)
                else:
                    met = not set(item["entities"]) & set(cycle["seen"]) and not self.visits.anyone_now(item["entities"])
            else:
                # Fehlt die Entität oder ist sie nicht erreichbar, gilt die Bedingung als nicht erfüllt
                state = self.hass.states.get(item["entity_id"])
                met = state is not None and state.state == item["state"] and now - state.last_changed >= timedelta(minutes=item["minutes"]) and (not item["since"] or state.last_changed <= self._since(cycle))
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
        # Eine Kopie: beginnt inzwischen der nächste Lauf, gelten für die Meldungen noch die Werte von diesem
        cycle = self.notifier.sample(machine, routine["event"]) if test else dict(cycle)
        task = self.hass.async_create_background_task(self._run(routine, machine, message, cycle, cycle["finished"], test), f"{DOMAIN} routine")
        self._runs[key] = task
        task.add_done_callback(lambda done: self._runs.pop(key, None) if self._runs.get(key) is done else None)

    async def _steps(self, routine: dict[str, Any], steps: list[dict[str, Any]], machine: Machine, message: str, finished: str | None, test: bool, cycle: dict[str, Any], *, group: bool = False, again: bool = False) -> None:
        for step in steps:
            if group and not test and self._over(machine, finished):
                return
            try:
                if step["type"] == "group":
                    await self._group(routine, step, machine, message, finished, test, cycle)
                    continue
                if test and step["type"] in ("wait", "remind"):
                    continue  # beim Testen nicht minutenlang warten
                if not test and step["type"] != "remind" and not self._in_hours(step):
                    continue
                await self.async_step(step, machine, message, finished, event=routine["event"], cycle=cycle, again=again, test=test)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("One step of a routine failed; the next one continues")

    async def _group(self, routine: dict[str, Any], group: dict[str, Any], machine: Machine, message: str, finished: str | None, test: bool, cycle: dict[str, Any]) -> None:
        """Einmal, danach immer wieder: nach jedem Abstand, solange die Bedingungen gelten und noch dieselbe Wäsche wartet."""
        await self._steps(routine, group["steps"], machine, message, finished, test, cycle, group=True)
        if test:
            return
        for _ in range(group["times"]):
            await _sleep(group["minutes"] * 60)
            # Ausserhalb eines Zeitraums verfällt nichts, wie bei "Erinnern": die Gruppe wartet bis zu dessen Beginn
            while not self._over(machine, finished) and (later := next((c for c in group["conditions"] if c["type"] == "time" and not in_window(dt_util.now(), c["from"], c["to"])), None)):
                await self._until(later["from"])
            if self._over(machine, finished):
                return
            now = self.tracker.cycles[machine.id]
            if not self.conditions_met(group["conditions"], now):
                return
            message = text(self.hass, "remind") if now["phase"] != RUNNING else self.notifier.event_message(routine["event"], machine, now)
            await self._steps(routine, group["steps"], machine, message, finished, test, cycle, group=True, again=True)

    def _over(self, machine: Machine, finished: str | None) -> bool:
        """Ausgeräumt, abgebrochen oder schon beim nächsten Abschnitt: was für den alten galt, ist erledigt."""
        cycle = self.tracker.cycles.get(machine.id)
        return cycle is None or cycle["phase"] == IDLE or cycle["finished"] != finished

    @staticmethod
    async def _until(clock: str) -> None:
        now = dt_util.now()
        await _sleep(max(1, (dt_util.as_utc(window_end(now, clock)) - dt_util.as_utc(now)).total_seconds()))

    @staticmethod
    def _in_hours(step: dict[str, Any]) -> bool:
        hours = step.get("hours")
        return hours is None or in_window(dt_util.now(), hours["from"], hours["to"])

    def _said(self, step: dict[str, Any], machine: Machine, event: str, finished: str | None, cycle: dict[str, Any], *, again: bool, test: bool) -> str:
        """Eigener Inhalt eines Schritts. Solange es derselbe Lauf ist, gilt sein jetziger Stand: der Verbrauch kommt oft erst nach dem Ende."""
        now = self.tracker.cycles.get(machine.id)
        if not test and now is not None and now["finished"] == finished:
            cycle = now
        # Eine Wiederholung sagt "Wartet noch", solange das Programm läuft aber weiter dasselbe
        return self.notifier.content_message(machine, step["content"], "remind" if again and cycle["phase"] != RUNNING else event, cycle, test=test)

    async def async_step(
        self, step: dict[str, Any], machine: Machine, message: str, finished: str | None = None, *, event: str, cycle: dict[str, Any], again: bool = False, test: bool = False
    ) -> bool:
        kind = step["type"]
        if kind == "push":
            if step["content"]:
                message = self._said(step, machine, event, finished, cycle, again=again, test=test)
            elif event == "done" and not again:
                message = self.notifier.with_others(machine, message)
            return await async_send(self.hass, step["targets"], self.notifier.push_payload(machine, message)) > 0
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
                    await self._until(step["hours"]["from"])
                now = self.tracker.cycles.get(machine.id)
                # Ausgeräumt oder schon der nächste Lauf: nicht mehr erinnern
                if now is None or now["phase"] not in (CREASING, DONE) or now["finished"] != finished:
                    break
                if set(step["unless"]) & set(now["seen"]):
                    break  # jemand war seither da
                message = self._said(step, machine, event, finished, cycle, again=True, test=test) if step["content"] else text(self.hass, "remind")
                await async_send(self.hass, step["targets"], self.notifier.push_payload(machine, message))
        return True

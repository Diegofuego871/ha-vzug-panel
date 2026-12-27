"""
Routinen: wenn eine Maschine etwas meldet und die Bedingungen stimmen, laufen die Schritte der Reihe nach.

Wo ein Ablauf steht, wird laufend gespeichert ("run"): der nächste Schritt (`step`), darin die Runde (`round`) und in einer Gruppe deren
nächster Schritt (`inner`), dazu das Ende der laufenden Pause (`until`). Nach einem Neustart geht er dort weiter. Ein Schritt, der etwas
auslöst, gilt schon vor dem Ausführen als erledigt: lieber fällt beim Neustart einer aus, als dass er zweimal kommt.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import Any

import voluptuous as vol
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, CoreState, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .calls import async_bounded_call
from .const import DOMAIN, MAX_AGE_MINUTES, STORE_RUNS
from .devices import Machine
from .notifier import Notifier, async_send, in_window, window_end
from .settings import Settings, flat_steps
from .sounds import Speakers
from .texts import text
from .tracker import CREASING, DONE, IDLE, RUNNING, Tracker, new_cycle, parse
from .visits import Visits

_LOGGER = logging.getLogger(__name__)
# Eigener Name, damit Tests nur diese Pausen verkürzen
_sleep = asyncio.sleep
# So lange nach dem Start von Home Assistant warten: Telefone, Medienplayer und Melder kommen erst nach und nach
SETTLE = 60
# Schritte, die dauern; alle anderen lösen etwas aus
LONG = ("wait", "remind", "group")
RUN = vol.Schema(
    {
        **{vol.Required(key): str for key in ("routine", "device", "message", "at")}, **{vol.Required(key): vol.Any(None, str) for key in ("finished", "until")},
        **{vol.Required(key): int for key in ("step", "round", "inner")}, vol.Required("shape"): list, vol.Required("cycle"): dict,
        # Schon beim Ereignis geprüft; False, wenn Home Assistant da noch am Starten war
        vol.Optional("checked", default=True): bool,
    }
)


def _shape(routine: dict[str, Any]) -> list[Any]:
    """Aufbau eines Ablaufs. Hat er sich geändert, stimmt eine gemerkte Stelle darin nicht mehr."""
    return [routine["event"], [[step["type"], [inner["type"] for inner in step.get("steps", ())]] for step in routine["steps"]]]


class Routines:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings, notifier: Notifier, visits: Visits) -> None:
        self.hass, self.tracker, self.settings, self.notifier, self.visits = hass, tracker, settings, notifier, visits
        self.speakers = Speakers(hass)
        self._runs: dict[str, asyncio.Task[None]] = {}
        """Nach Routine; ein Testlauf hat einen eigenen Schlüssel und läuft neben dem echten"""
        self._records: dict[str, dict[str, Any]] = {}
        """Stand der laufenden Abläufe, nach Routine"""
        self._waiting: dict[str, dict[str, Any]] = {}
        """Von vor dem Neustart, noch nicht fortgesetzt"""
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_RUNS)
        self._unsubs: list[CALLBACK_TYPE] = []
        self._ready = asyncio.Event()
        """Personen, Melder und Telefone sind da: eine Minute nach dem Start von Home Assistant"""
        notifier.ready = self._ready.is_set
        notifier.routine_targets = self.targets
        notifier.decided_by_routine = self.decided
        notifier.greeted_by_routine = self.greeted

    def targets(self, device_id: str) -> set[str]:
        return {t for r in self.settings.routines if r["device_id"] == device_id for s in flat_steps(r) if s["type"] in ("push", "remind") for t in s["targets"]}

    def greeted(self, device_id: str) -> set[str]:
        """Empfänger, denen eine eingeschaltete Routine den Start meldet."""
        return {t for r in self.settings.routines if r["device_id"] == device_id and r["enabled"] and r["event"] == "start" for s in flat_steps(r) if s["type"] == "push" for t in s["targets"]}

    def decided(self, device_id: str, step_type: str) -> set[str]:
        """Empfänger, für die eine eingeschaltete Fertig-Routine entscheidet: ihre Bedingungen sollen gelten, also schweigt die allgemeine Meldung."""
        routines = [r for r in self.settings.routines if r["device_id"] == device_id and r["enabled"] and r["event"] == "done"]
        found = {t for r in routines for s in flat_steps(r) if s["type"] == step_type for t in s["targets"]}
        if step_type == "remind":
            # Eine Meldung in einer Gruppe wiederholt sich und erinnert damit schon
            found |= {t for r in routines for group in r["steps"] if group["type"] == "group" for s in group["steps"] if s["type"] == "push" for t in s["targets"]}
        return found

    async def async_start(self) -> None:
        data = await self._store.async_load()
        runs, visits = (data.get("runs"), data.get("visits")) if isinstance(data, dict) else (None, None)
        for key, value in runs.items() if isinstance(runs, dict) else ():
            try:
                self._waiting[key] = RUN(value)
            except vol.Invalid:
                _LOGGER.warning("One damaged unfinished routine was dropped")
        self.visits.recall(visits)
        if self.hass.state is CoreState.running:
            self._ready.set()
        self.tracker.async_listen(self._on_event)

    @callback
    def async_resume(self) -> None:
        """Erst wenn die Laufverfolgung ihre Geräte kennt und Home Assistant gestartet ist."""
        self._unsubs = [self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._stopping), self.settings.async_listen(self._settings_changed)]
        self._unsubs.append(async_at_started(self.hass, self._resume))

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        tasks = list(self._runs.values())
        for task in tasks:
            task.cancel()
        # Warten, damit die Lautsprecher zurückgestellt sind, bevor Home Assistant weitermacht
        if tasks:
            await asyncio.wait(tasks, timeout=15)
        # Sofort schreiben: ein verzögerter Termin legte die Datei nach dem Entfernen wieder an
        await self._store.async_save(self._data())

    @callback
    def _settings_changed(self) -> None:
        """Pausiert, ausgeschaltet oder gelöscht: der laufende Ablauf endet sofort. Andere Änderungen lassen ihn weiterlaufen."""
        for key, run in [*self._waiting.items(), *self._records.items()]:
            if self.settings.device(run["device"])["paused"] or not any(r["id"] == key and r["enabled"] for r in self.settings.routines):
                self._waiting.pop(key, None)
                self._records.pop(key, None)
                if task := self._runs.get(key):
                    task.cancel()
                self._store.async_delay_save(self._data, 1)

    # ----- Stand merken und fortsetzen -----

    def _data(self) -> dict[str, Any]:
        # Besuche auch ohne laufenden Ablauf: der nächste fragt vielleicht, ob in den letzten Minuten jemand da war
        return {"runs": {**self._waiting, **self._records}, "visits": self.visits.kept()}

    @callback
    def _stopping(self, _event: Event) -> None:
        self._store.async_delay_save(self._data, 1)

    @callback
    def _save(self, run: dict[str, Any]) -> None:
        if self._records.get(run["routine"]) is run:  # ein Probelauf wird nicht fortgesetzt
            self._store.async_delay_save(self._data, 1)

    @callback
    def _move(self, run: dict[str, Any], **place: int) -> None:
        run.update(place, until=None, at=dt_util.utcnow().isoformat())
        self._save(run)

    async def _pause(self, run: dict[str, Any], seconds: float) -> None:
        """Nach einem Neustart nur noch der Rest. `until` bleibt stehen, bis der Ablauf weiterrückt."""
        now = dt_util.utcnow()
        if until := parse(run["until"]):
            seconds = (until - now).total_seconds()
        else:
            run["until"] = (now + timedelta(seconds=seconds)).isoformat()
            self._save(run)
        await _sleep(max(0.0, seconds))

    @callback
    def _resume(self, _hass: HomeAssistant) -> None:
        if not self._ready.is_set():
            self._unsubs.append(async_call_later(self.hass, SETTLE, self._settled))
        waiting, self._waiting = self._waiting, {}
        for key, run in waiting.items():
            routine = next((r for r in self.settings.routines if r["id"] == key and r["enabled"]), None)
            machine = self.tracker.machines.get(run["device"])
            # Inzwischen meldete die Maschine schon das nächste Mal, oder die Routine wurde geändert
            if key in self._records or routine is None or machine is None or self.settings.device(machine.id)["paused"] or _shape(routine) != run["shape"] or run["step"] >= len(routine["steps"]):
                continue
            place, since = "after" if run["step"] < 0 else routine["steps"][run["step"]]["type"], parse(run["until"]) or parse(run["at"])
            # Was für damals gedacht war, verfällt. Erinnern und Wiederholen prüfen selbst, ob die Wäsche noch wartet
            if place not in ("remind", "group") and (since is None or dt_util.utcnow() - since > timedelta(minutes=MAX_AGE_MINUTES)):
                continue
            run["cycle"] = {**new_cycle(), **{k: v for k, v in run["cycle"].items() if k in new_cycle()}}
            self._begin(routine, machine, run, resumed=True)
        self._store.async_delay_save(self._data, 1)

    @callback
    def _settled(self, _now: datetime) -> None:
        self._ready.set()

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        if self.settings.device(machine.id)["paused"]:
            return
        for routine in self.settings.routines:
            if routine["device_id"] != machine.id or not routine["enabled"]:
                continue
            if routine["event"] == "soon":
                end = parse(cycle["end"])
                if not self._ready.is_set():
                    continue  # der Takt kommt gleich wieder
                if event not in ("tick", "update", "start") or cycle["phase"] != RUNNING or end is None or routine["id"] in cycle["soon"]:
                    continue
                left = end - dt_util.utcnow()
                if not timedelta(0) < left <= timedelta(minutes=routine["minutes"]):
                    continue
                cycle["soon"].append(routine["id"])
                self.tracker.async_save()
            elif routine["event"] != event:
                continue
            if not self._ready.is_set():
                # Endet ein Programm, während Home Assistant startet, fehlen Personen und Melder noch: erst danach prüfen
                self.async_run(routine, machine, cycle, checked=False)
            elif any(item["type"] == "after" for item in routine["conditions"]) or self.conditions_met(routine["conditions"], cycle):
                self.async_run(routine, machine, cycle)

    @staticmethod
    def _since(cycle: dict[str, Any]) -> datetime:
        """Ende des Programms; solange es läuft, sein Start."""
        return parse(cycle["start"] if cycle["phase"] == RUNNING else cycle["finished"]) or dt_util.utcnow()

    async def _after(self, routine: dict[str, Any], machine: Machine, run: dict[str, Any]) -> bool:
        """Wartet bis "X Minuten danach" und prüft die Bedingungen, falls es nicht schon geschah; False, wenn sich die Routine inzwischen erledigt hat."""
        minutes = max((item["minutes"] for item in routine["conditions"] if item["type"] == "after"), default=0)
        if minutes:
            await self._pause(run, max(0.0, (self._since(run["cycle"]) + timedelta(minutes=minutes) - dt_util.utcnow()).total_seconds()))
        elif run["checked"]:
            return True
        if self._over(machine, run["finished"]) or self._records.get(run["routine"]) is not run:
            return False
        return self.conditions_met(routine["conditions"], self.tracker.cycles[machine.id])

    async def _run(self, routine: dict[str, Any], machine: Machine, run: dict[str, Any], test: bool, resumed: bool) -> None:
        try:
            if resumed:
                await _sleep(SETTLE)
            elif not test:
                await self._ready.wait()
            if run["step"] < 0:
                if not test and not await self._after(routine, machine, run):
                    return
                self._move(run, step=0)
            await self._steps(routine, routine["steps"], "step", machine, run, test)
        except asyncio.CancelledError:
            raise  # abgelöst, oder Home Assistant stoppt: dann bleibt der Stand für den nächsten Start
        except Exception:
            _LOGGER.exception("A routine failed")
        finally:
            if (task := asyncio.current_task()) and not task.cancelling() and self._records.get(run["routine"]) is run:
                del self._records[run["routine"]]
                self._store.async_delay_save(self._data, 1)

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
    def async_run(self, routine: dict[str, Any], machine: Machine, cycle: dict[str, Any], *, test: bool = False, checked: bool = True) -> None:
        """Ein neuer Lauf derselben Routine löst den alten ab, ein Test nur einen Test."""
        message = text(self.hass, "test") if test else self.notifier.event_message(routine["event"], machine, cycle)
        # Eine Kopie: beginnt inzwischen der nächste Lauf, gelten für die Meldungen noch die Werte von diesem
        cycle = self.notifier.sample(machine, routine["event"]) if test else dict(cycle)
        run = {
            "routine": routine["id"], "device": machine.id, "shape": _shape(routine), "message": message, "cycle": cycle, "finished": cycle["finished"],
            "step": -1, "round": 0, "inner": 0, "until": None, "at": dt_util.utcnow().isoformat(), "checked": checked,
        }
        self._begin(routine, machine, run, test=test)

    @callback
    def _begin(self, routine: dict[str, Any], machine: Machine, run: dict[str, Any], *, test: bool = False, resumed: bool = False) -> None:
        key = f"test {run['routine']}" if test else run["routine"]
        if old := self._runs.get(key):
            old.cancel()
        if not test:
            self._records[key] = run
            self._save(run)
        task = self.hass.async_create_background_task(self._run(routine, machine, run, test, resumed), f"{DOMAIN} routine")
        self._runs[key] = task
        task.add_done_callback(lambda done: self._runs.pop(key, None) if self._runs.get(key) is done else None)

    async def _steps(self, routine: dict[str, Any], steps: list[dict[str, Any]], place: str, machine: Machine, run: dict[str, Any], test: bool, *, message: str | None = None) -> None:
        """`place`: wo der Stand steht, "step" für den Ablauf, "inner" in einer Gruppe. `message`: ab der zweiten Runde einer Gruppe."""
        group = place == "inner"
        for index in range(run[place], len(steps)):
            step = steps[index]
            if group and not test and self._over(machine, run["finished"]):
                return
            if step["type"] not in LONG:
                self._move(run, **{place: index + 1})
            try:
                if step["type"] == "group":
                    await self._group(routine, step, machine, run, test)
                elif test and step["type"] in LONG:
                    pass  # beim Testen nicht minutenlang warten
                elif step["type"] == "wait":
                    if run["until"] or self._in_hours(step):
                        await self._pause(run, step["minutes"] * 60)
                elif step["type"] == "remind":
                    await self._remind(routine, step, machine, run)
                elif test or self._in_hours(step):
                    await self.async_step(step, machine, message or run["message"], run["finished"], event=routine["event"], cycle=run["cycle"], again=message is not None, test=test)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("One step of a routine failed; the next one continues")
            if step["type"] in LONG:
                self._move(run, **({"inner": index + 1} if group else {"step": index + 1, "round": 0, "inner": 0}))

    async def _remind(self, routine: dict[str, Any], step: dict[str, Any], machine: Machine, run: dict[str, Any]) -> None:
        for count in range(run["round"], step["times"]):
            await self._pause(run, step["minutes"] * 60)
            # Ausserhalb der Stunden verfällt nichts: die Erinnerung wartet bis zu deren Beginn
            while not self._in_hours(step):
                await self._until(step["hours"]["from"])
            now = self.tracker.cycles.get(machine.id)
            # Ausgeräumt oder schon der nächste Lauf: nicht mehr erinnern
            if now is None or now["phase"] not in (CREASING, DONE) or now["finished"] != run["finished"]:
                return
            if set(step["unless"]) & set(now["seen"]):
                return  # jemand war seither da
            self._move(run, round=count + 1)
            message = self._said(step, machine, routine["event"], run["finished"], run["cycle"], again=True, test=False) if step["content"] else text(self.hass, "remind")
            await self.notifier.async_tell(machine, step["targets"], message)

    async def _group(self, routine: dict[str, Any], group: dict[str, Any], machine: Machine, run: dict[str, Any], test: bool) -> None:
        """Einmal, danach immer wieder: nach jedem Abstand, solange die Bedingungen gelten und noch dieselbe Wäsche wartet. `inner` -1: in der Pause vor der Runde."""
        finished = run["finished"]
        while True:
            if run["inner"] < 0:
                await self._pause(run, group["minutes"] * 60)
                # Ausserhalb eines Zeitraums verfällt nichts, wie bei "Erinnern": die Gruppe wartet bis zu dessen Beginn
                while not self._over(machine, finished) and (later := next((c for c in group["conditions"] if c["type"] == "time" and not in_window(dt_util.now(), c["from"], c["to"])), None)):
                    await self._until(later["from"])
                if self._over(machine, finished) or not self.conditions_met(group["conditions"], self.tracker.cycles[machine.id]):
                    return
                self._move(run, inner=0)
            message, now = None, self.tracker.cycles.get(machine.id)
            if run["round"] and now is not None:
                message = text(self.hass, "remind") if now["phase"] != RUNNING else self.notifier.event_message(routine["event"], machine, now)
            await self._steps(routine, group["steps"], "inner", machine, run, test, message=message)
            if test or run["round"] >= group["times"]:
                return
            self._move(run, round=run["round"] + 1, inner=-1)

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
            if not test:
                return await self.notifier.async_tell(machine, step["targets"], message)
            return await async_send(self.hass, step["targets"], self.notifier.push_payload(machine, message)) > 0
        if kind == "sound":
            return await self.speakers.async_play(step)
        if kind == "action":
            return await async_bounded_call(self.hass, step["entity_id"].partition(".")[0], step["service"], {"entity_id": step["entity_id"]})
        raise ValueError(kind)


async def async_remove(hass: HomeAssistant) -> None:
    await Store(hass, 1, STORE_RUNS).async_remove()

"""
Pushmeldung, Erinnerungen und Live-Aktivität je Maschine.

Beide sind unabhängig: eigener Schalter, eigene Empfänger, eigene Kennung (`tag`). Stand und Fristen liegen im Lauf (tracker.py) und überleben
einen Neustart. Felder der Live-Aktivität: https://companion.home-assistant.io/docs/notifications/live-activities
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, time, timedelta
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.util import dt as dt_util, slugify

from .calls import async_bounded_call
from .const import DOMAIN, LIVE_INTERVAL, LIVE_PROGRAM, LIVE_TEST, LIVE_TEST_KEEP, LIVE_TEST_STEP, PANEL_URL_PATH
from .content import ALL, Piece, compose
from .devices import Machine
from .settings import Settings
from .texts import decimal, text
from .tracker import CREASING, DONE, RUNNING, Tracker, new_cycle, parse

_LOGGER = logging.getLogger(__name__)
_sleep = asyncio.sleep

ACK, LATER = "VZUG_PANEL_ACK_", "VZUG_PANEL_LATER_"
EVENT_ACTION = "mobile_app_notification_action"
# Android meldet weggewischte Meldungen. Das Ereignis für iOS gibt es in Home Assistant 2026.12 noch nicht: dort holt die nächste Aktualisierung die Anzeige zurück
EVENTS_DISMISSED = ("mobile_app_notification_cleared", "mobile_app_live_activity_dismissed")
# Grund der Karte auf dem iPhone, wenn sie die Farbe des Geräts trägt
DARK = "#0b0d12"
PHONE = "notify.mobile_app_"
# Android: eigene Kanäle mit eigenem Ton, so heissen sie in den Einstellungen des Telefons. Ein anderer Name wäre ein neuer Kanal: was der Nutzer eingestellt hat, ginge verloren
CHANNEL, CHANNEL_LIVE = "V-ZUG Panel", "V-ZUG Panel Live"
# Schreibt eine Routine so kurz vor "Später erinnern", genügt ihre Meldung
SAME_REMINDER = timedelta(minutes=5)
NOT_A_TARGET = ("notify", "send_message", "persistent_notification")
ICONS = {"wash": "mdi:washing-machine", "dry": "mdi:tumble-dryer", "dish": "mdi:dishwasher", "other": "mdi:stove"}


def notify_targets(hass: HomeAssistant) -> list[str]:
    return sorted(f"notify.{name}" for name in hass.services.async_services_for_domain("notify") if name not in NOT_A_TARGET)


def mixed(color: str, other: str, part: float) -> str:
    """Zwei Farben mischen, wie color-mix(in srgb, …) im Panel."""
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * part + int(other[i:i + 2], 16) * (1 - part)):02x}" for i in (1, 3, 5))


def in_window(now: datetime, start: str, end: str) -> bool:
    """Liegt die Ortszeit im Fenster? Über Mitternacht erlaubt; gleiche Zeiten heissen den ganzen Tag."""
    clock = now.strftime("%H:%M")
    return start <= clock < end if start < end else clock >= start or clock < end


def window_end(now: datetime, end: str) -> datetime:
    at = datetime.combine(now.date(), time.fromisoformat(end), tzinfo=now.tzinfo)
    return at if at > now else datetime.combine(now.date() + timedelta(days=1), time.fromisoformat(end), tzinfo=now.tzinfo)


def phone_owners(hass: HomeAssistant) -> dict[str, str]:
    """
    Benutzer hinter jedem Telefon. Der Inhalt eines Knopf-Ereignisses ist fälschbar, beglaubigt ist nur der Benutzer des Telefons.
    Gehört ein Dienstname Telefonen verschiedener Benutzer, gilt er für niemanden (Regel aus Alarmageddon).
    """
    owners: dict[str, set[str]] = {}
    for entry in hass.config_entries.async_entries("mobile_app"):
        if (name := entry.data.get("device_name")) and (user := entry.data.get("user_id")):
            owners.setdefault(f"notify.{slugify(f'mobile_app_{name}')}", set()).add(user)
    return {service: next(iter(users)) for service, users in owners.items() if len(users) == 1}


async def async_send(hass: HomeAssistant, targets: list[str], payload: dict[str, Any]) -> int:
    """An jeden Empfänger einzeln und gleichzeitig: ein totes Telefon hält die anderen nicht auf. Anzahl der Zustellungen."""
    results = await asyncio.gather(*(async_bounded_call(hass, "notify", target.partition(".")[2], payload) for target in dict.fromkeys(targets)))
    return sum(results)


class Notifier:
    def __init__(self, hass: HomeAssistant, tracker: Tracker, settings: Settings) -> None:
        self.hass, self.tracker, self.settings = hass, tracker, settings
        self._unsubs: list[CALLBACK_TYPE] = []
        # Zusätzliche Empfänger, die eine Routine gerade anschreibt: ihre Knöpfe gelten auch
        self.routine_targets: Callable[[str], set[str]] = lambda device_id: set()
        self.decided_by_routine: Callable[[str, str], set[str]] = lambda device_id, step_type: set()
        # Kurz nach dem Start von Home Assistant fehlen die Telefone noch: Meldungen warten so lange
        self.ready: Callable[[], bool] = lambda: True
        self.greeted_by_routine: Callable[[str], set[str]] = lambda device_id: set()
        # Reihenfolge der Meldungen je Kennung: ein Beenden darf den Start nie überholen
        self._locks: dict[str, asyncio.Lock] = {}
        self._live_tests: dict[str, asyncio.Task[None]] = {}

    @callback
    def async_start(self) -> None:
        self.tracker.async_listen(self._on_event)
        self._unsubs = [self.hass.bus.async_listen(EVENT_ACTION, self._on_button)]
        self._unsubs += [self.hass.bus.async_listen(event, self._on_dismissed) for event in EVENTS_DISMISSED]

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        for test in list(self._live_tests.values()):
            test.cancel()

    def _background(self, tag: str, targets: list[str], payload: dict[str, Any]) -> None:
        async def run() -> None:
            async with self._locks.setdefault(tag, asyncio.Lock()):
                await async_send(self.hass, targets, payload)

        self.hass.async_create_background_task(run(), f"{DOMAIN} notify")

    # ----- Pushmeldung -----

    def push_tag(self, device_id: str) -> str:
        return f"{DOMAIN}_{device_id}"[:64]

    def push_payload(self, machine: Machine, message: str, *, buttons: bool = True, options: dict[str, Any] | None = None) -> dict[str, Any]:
        url, options = f"/{PANEL_URL_PATH}", options or self.settings.device(machine.id)
        data: dict[str, Any] = {
            "tag": self.push_tag(machine.id), "group": DOMAIN, "channel": CHANNEL, "url": url, "clickAction": url,
            # iOS: weisses Symbol auf einem Kreis in `color`. Android färbt mit `color` das kleine Symbol
            "notification_icon": self.symbol(machine, options), "notification_icon_color": "#ffffff", "color": options["color"],
        }
        if buttons:
            data["actions"] = [
                {"action": f"{ACK}{machine.id}", "title": text(self.hass, "ack")},
                {"action": f"{LATER}{machine.id}", "title": text(self.hass, "later")},
            ]
        return {"title": self.name(machine, options), "message": message, "data": data}

    def name(self, machine: Machine, options: dict[str, Any] | None = None) -> str:
        """Der eigene Anzeigename, sonst der aus Home Assistant."""
        return (options or self.settings.device(machine.id))["name"] or machine.name

    def kind(self, machine: Machine, options: dict[str, Any] | None = None) -> str:
        chosen = (options or self.settings.device(machine.id))["kind"]
        return machine.kind if chosen == "auto" else chosen

    def found(self, cycle: dict[str, Any]) -> dict[str, str | None]:
        """Was über einen Lauf bekannt ist, fertig zum Anzeigen. Läuft er noch, ist die Uhrzeit das gemeldete Ende."""
        start, end = parse(cycle["start"]) if cycle["start_known"] else None, parse(cycle["finished"])
        clock = end or parse(cycle["end"])
        found = {"program": cycle["program"], "time": text(self.hass, "clock", time=dt_util.as_local(clock).strftime("%H:%M")) if clock else None}
        if start and end and end > start:
            hours, minutes = divmod(max(1, round((end - start).total_seconds() / 60)), 60)
            found["duration"] = text(self.hass, "hours", h=hours, m=minutes)
        if cycle["noted"]:  # sonst gehörte der Verbrauch noch zum vorigen Programm
            found |= {key: f"{decimal(self.hass, cycle[key])} {unit}" for key, unit in (("energy", "kWh"), ("water", "l")) if cycle[key]}
        return found

    def _span(self, minutes: int) -> str:
        hours, rest = divmod(minutes, 60)
        return text(self.hass, "hours" if hours else "minutes", h=hours, m=rest)

    def done_message(self, machine: Machine, cycle: dict[str, Any], options: dict[str, Any] | None = None) -> str:
        options, found = options or self.settings.device(machine.id), self.found(cycle)
        details = ", ".join(found[key] for key in options["push_details"] if found.get(key))
        first = text(self.hass, f"done_{self.kind(machine, options)}")
        return f"{first} {details.removesuffix('.')}." if details else first

    def test_message(self, machine: Machine, options: dict[str, Any]) -> str:
        """Fertig-Meldung mit den gewählten Details."""
        return f"{text(self.hass, 'test_program')}: {self.done_message(machine, self.sample(machine, 'done', options), options)}"

    def sample(self, machine: Machine, event: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
        """Ein Lauf zum Testen: letzter Verbrauch, sonst erfundene Werte."""
        cycle, now = self.tracker.cycles[machine.id], dt_util.utcnow()
        sample = {**new_cycle(), "program": cycle["last_program"] or text(self.hass, "test_program"), "start": (now - timedelta(minutes=112)).isoformat(), "start_known": True}
        if event in ("start", "soon"):
            return {**sample, "phase": RUNNING, "end": (now + timedelta(minutes=112 if event == "start" else 10)).isoformat()}
        water = cycle["water"] or (None if self.kind(machine, options) == "dry" else "46")
        return {**sample, "phase": DONE, "finished": now.isoformat(), "noted": True, "energy": cycle["energy"] or "0.5", "water": water}

    def symbol(self, machine: Machine, options: dict[str, Any]) -> str:
        return ICONS[self.kind(machine, options)] if options["symbol"] == "auto" else f"mdi:{options['symbol']}"

    def with_others(self, machine: Machine, message: str, options: dict[str, Any] | None = None) -> str:
        """Hängt an, wie lange andere Geräte noch laufen, sofern beim Gerät eingeschaltet."""
        options = options or self.settings.device(machine.id)
        if not options["others"]:
            return message
        return "\n".join([message, *self.others_left(machine, [ALL] if options["others_all"] else options["others_devices"])])

    def _left(self, end: datetime, now: datetime) -> str:
        return self._span(max(1, round((end - now).total_seconds() / 60)))

    def others_left(self, machine: Machine, devices: list[str]) -> list[str]:
        """Je Gerät, das noch läuft, eine Zeile, das nächste Ende zuerst. Gerechnet wird beim Senden, nicht beim Ende des Programms."""
        now, found = dt_util.utcnow(), []
        for key, other in self.tracker.machines.items():
            cycle = self.tracker.cycles.get(key)
            if key == machine.id or cycle is None or cycle["phase"] != RUNNING or not (ALL in devices or key in devices):
                continue
            end = parse(cycle["end"])
            if end is None or end <= now:  # kein Ende gemeldet oder darüber hinaus
                if not self.tracker.reachable(key):
                    continue  # ob es noch läuft, weiss niemand
                found.append((dt_util.utc_from_timestamp(2**33), text(self.hass, "left_plain", name=self.name(other))))
                continue
            duration = self._left(end, now)
            found.append((end, text(self.hass, "left", name=self.name(other), duration=duration, time=dt_util.as_local(end).strftime("%H:%M"))))
        return [line for _, line in sorted(found)]

    def event_message(self, event: str, machine: Machine, cycle: dict[str, Any]) -> str:
        return self.done_message(machine, cycle) if event == "done" else self.sentence(event, machine, cycle)

    def sentence(self, event: str, machine: Machine, cycle: dict[str, Any]) -> str:
        if event == "soon" and (end := parse(cycle["end"])):
            return text(self.hass, "soon", minutes=max(1, round((end - dt_util.utcnow()).total_seconds() / 60)))
        return text(self.hass, event if event in ("crease", "start", "remind") else f"done_{self.kind(machine)}")

    def content_message(self, machine: Machine, content: list[Piece], event: str, cycle: dict[str, Any], *, test: bool = False) -> str:
        """Eigener Inhalt aus Text und Bausteinen, mit den Werten in diesem Augenblick."""
        now, found = dt_util.utcnow(), self.found(cycle)
        finished, end = parse(cycle["finished"]), parse(cycle["end"])
        if finished and (minutes := 15 if test else int((now - finished).total_seconds() // 60)) > 0:
            found["since"] = self._span(minutes)
        if cycle["phase"] == RUNNING and end and end > now:
            found["left"] = self._span(max(1, round((end - now).total_seconds() / 60)))
        found |= {"sentence": self.sentence(event, machine, cycle), "name": self.name(machine)}
        said = compose(content, lambda piece: "\n".join(self.others_left(machine, piece["devices"])) if piece["key"] == "others" else found.get(piece["key"]))
        # Fehlt alles, soll trotzdem etwas ankommen
        return said or found["sentence"]

    def _push(self, machine: Machine, options: dict[str, Any], message: str, step_type: str = "push") -> None:
        decided = self.decided_by_routine(machine.id, step_type)
        if targets := [target for target in options["recipients"] if target not in decided]:
            self._background(self.push_tag(machine.id), targets, self.push_payload(machine, message))

    async def async_tell(self, machine: Machine, targets: list[str], message: str) -> bool:
        """Meldung einer Routine. Wer sie bekommen hat, ist gemerkt: beim nächsten Lauf ist sie überholt."""
        cycle = self.tracker.cycles.get(machine.id)
        # Andere Dienste, etwa ein Chat, zeigten das Entfernen als Text
        if cycle is not None and (new := [target for target in targets if target.startswith(PHONE) and target not in cycle["told"]]):
            cycle["told"] = [*cycle["told"], *new]
            self.tracker.async_save()
        if cycle is not None and (later := cycle["later"]) and (at := parse(later["at"])) and at - dt_util.utcnow() <= SAME_REMINDER:
            left = [target for target in later["targets"] if target not in targets]
            cycle["later"] = {**later, "targets": left} if left else None
            self.tracker.async_save()
        # Gleiche Sperre wie beim Entfernen der alten Meldung: es darf diese hier nicht überholen
        async with self._locks.setdefault(self.push_tag(machine.id), asyncio.Lock()):
            return await async_send(self.hass, targets, self.push_payload(machine, message)) > 0

    def _quiet_until(self, options: dict[str, Any]) -> datetime | None:
        now = dt_util.now()
        if options["quiet"] and in_window(now, options["quiet_from"], options["quiet_to"]):
            return window_end(now, options["quiet_to"])
        return None

    # ----- Ereignisse -----

    @callback
    def _on_event(self, event: str, machine: Machine, cycle: dict[str, Any]) -> None:
        options = self.settings.device(machine.id)
        self._live(event, machine, cycle, options)
        if event == "start":
            # Neuer Lauf: die alte Fertig-Meldung ist überholt. Meldet eine Routine den Start, ersetzt sie die alte; ein Entfernen könnte sie überholen
            general, told = options["recipients"] if options["push"] else [], cycle["told"]
            greeted = set() if options["paused"] else self.greeted_by_routine(machine.id)
            if targets := [*general, *(target for target in told if target not in greeted)]:
                self._background(self.push_tag(machine.id), targets, {"message": "clear_notification", "data": {"tag": self.push_tag(machine.id)}})
        elif event == "acknowledged":
            targets = [*options["recipients"], *self.routine_targets(machine.id)]
            if targets:
                self._background(self.push_tag(machine.id), targets, {"message": "clear_notification", "data": {"tag": self.push_tag(machine.id)}})
        if event in ("start", "acknowledged") and cycle["told"]:
            cycle["told"] = []
            self.tracker.async_save()
        now = dt_util.utcnow()
        if event == "tick" and not self.ready():
            return
        if event == "tick" and cycle["later"] and not options["paused"]:
            self._later(machine, cycle, options, now)
        if not options["push"] or not options["recipients"] or options["paused"]:
            return
        if event == "done":
            if (until := self._quiet_until(options)) or not self.ready():
                cycle["push_at"] = (until or now).isoformat()
            else:
                self._push(machine, options, self.with_others(machine, self.done_message(machine, cycle), options))
            if options["remind"]:
                cycle["remind"] = {"at": ((until or now) + timedelta(minutes=options["remind_minutes"])).isoformat(), "count": 0}
            self.tracker.async_save()
        elif event == "tick" and cycle["phase"] in (CREASING, DONE):
            if (at := parse(cycle["push_at"])) and now >= at:
                if until := self._quiet_until(options):  # hat begonnen, während die Meldung auf den Start wartete
                    cycle["push_at"] = until.isoformat()
                    self.tracker.async_save()
                    return
                cycle["push_at"] = None
                # Eine Erinnerung gleich danach ersetzte die Meldung
                if (remind := cycle["remind"]) and not remind["count"]:
                    remind["at"] = (now + timedelta(minutes=options["remind_minutes"])).isoformat()
                self.tracker.async_save()
                self._push(machine, options, self.with_others(machine, self.done_message(machine, cycle), options))
            remind = cycle["remind"]
            if remind and (at := parse(remind["at"])) and now >= at:
                if set(options["remind_unless"]) & set(cycle["seen"]) or not (options["remind"] or remind.get("asked")):
                    cycle["remind"] = None  # jemand war seither da, oder die Erinnerungen sind inzwischen ausgeschaltet
                elif until := self._quiet_until(options):
                    remind["at"] = until.isoformat()
                else:
                    count = remind["count"] + 1
                    again = options["remind"] and count < options["remind_times"]
                    cycle["remind"] = {"at": (now + timedelta(minutes=options["remind_minutes"])).isoformat(), "count": count} if again else None
                    self._push(machine, options, text(self.hass, "remind"), "remind")
                self.tracker.async_save()

    def _later(self, machine: Machine, cycle: dict[str, Any], options: dict[str, Any], now: datetime) -> None:
        """Die Erinnerung für Telefone, die "Später" gedrückt haben und keine allgemeine Meldung bekommen."""
        later = cycle["later"]
        if (at := parse(later["at"])) and now < at:
            return
        if until := self._quiet_until(options):
            later["at"] = until.isoformat()
        else:
            cycle["later"] = None
            if not set(options["remind_unless"]) & set(cycle["seen"]):
                self._background(self.push_tag(machine.id), later["targets"], self.push_payload(machine, text(self.hass, "remind")))
        self.tracker.async_save()

    # ----- Live-Aktivität -----

    @staticmethod
    def _live_moves(options: dict[str, Any]) -> bool:
        """Zeigt sie etwas, das unterwegs nachgeführt werden muss? Der Countdown läuft auf dem Telefon."""
        return options["live_bar"] != "none" or options["live_side"] != "end" or options["live_line"] == "left"

    def live_payload(self, machine: Machine, cycle: dict[str, Any], options: dict[str, Any], *, update: bool, done: bool = False) -> dict[str, Any]:
        """
        iPhone: Name, darunter der Countdown oder der Text, rechts `critical_text`, unten der Balken. Android: Name und Countdown, Balken, Text; dort
        gibt es keine Stelle rechts, darum stehen die Prozente zum Countdown auch im Text. Die Restzeit als Text ("left") läuft nicht von selbst. Ohne `progress` zeichnet das iPhone zum Countdown trotzdem einen Balken.
        live.js zeichnet dasselbe als Vorschau.
        """
        now = dt_util.utcnow()
        url, color = f"/{PANEL_URL_PATH}", options["color"]
        bar = {"progress_max": 100, **({"progress_bar_direction": "decreasing"} if options["live_bar"] == "drain" else {})}
        data: dict[str, Any] = {
            "tag": self.live_tag(machine.id), "channel": CHANNEL_LIVE, "live_update": True, "notification_icon": self.symbol(machine, options), "notification_icon_color": color, "color": color,
            "url": url, "clickAction": url, "alert_once": True, "sticky": True,
        }
        if options["live_back_done" if done else "live_back"] == "color":
            data |= {"background_color": mixed(color, DARK, 0.38), "notification_icon_color": mixed(color, "#ffffff", 0.75)}
        if update:
            data["silent"] = True
        start, end = parse(cycle["start"]), parse(cycle["end"])
        message = text(self.hass, "live_done" if done else "live_run_plain")
        if done:
            if options["live_bar"] != "none":
                data |= {"progress": 100, **bar}
            # Ausdrücklich leer: fehlt die Angabe, schreibt das iPhone zum vollen Balken "100%" hin
            data["critical_text"] = ""
        elif end is not None and end > now:
            clock = dt_util.as_local(end).strftime("%H:%M")
            message, side = text(self.hass, "live_run", time=clock), text(self.hass, "live_end", time=clock)
            if options["live_line"] == "left":
                message = text(self.hass, "live_left", duration=self._left(end, now))
            if start is not None and start <= now:
                percent = min(99, round((now - start) / (end - start) * 100))
                if options["live_bar"] != "none":
                    data |= {"progress": percent, **bar}
                if options["live_side"] != "end":
                    side = f"{percent}%" if options["live_side"] == "percent" else f"{percent}% · {clock}"
                    if options["live_line"] == "count":
                        message = f"{percent}% · {message}"
            data["critical_text"] = side
            if options["live_line"] == "count":
                data |= {"chronometer": True, "when": int(end.timestamp())}
        if done:
            pass  # was lief, ist jetzt nicht mehr wichtig
        elif program := cycle["program"]:
            if options["live_line"] == "left" and len(program) > LIVE_PROGRAM:
                # Das iPhone zeigt höchstens zwei Zeilen, die Restzeit muss Platz haben
                program = f"{program[:LIVE_PROGRAM].rstrip()}…"
            message = program if options["live_line"] == "program" else f"{program} · {message}"
        elif options["live_line"] == "program":
            message = text(self.hass, "live_run_plain")
        return {"title": self.name(machine, options), "message": message, "data": data}

    def live_tag(self, device_id: str) -> str:
        return f"vzug_live_{device_id}"[:64]

    async def async_test_live(self, machine: Machine, options: dict[str, Any]) -> bool:
        """
        Probelauf mit dem Entwurf: ein erfundenes Programm von 30 Sekunden bis "Fertig", danach verschwindet die Anzeige.
        Eigene Kennung, damit eine echte Live-Aktivität derselben Maschine unberührt bleibt.
        """
        if old := self._live_tests.get(machine.id):
            old.cancel()
            await asyncio.wait([old])
        now, targets = dt_util.utcnow(), options["live_recipients"]
        cycle = {**new_cycle(), "program": text(self.hass, "test_program"), "start": now.isoformat(), "end": (now + timedelta(seconds=LIVE_TEST)).isoformat()}
        tag = f"vzug_live_test_{machine.id}"[:64]

        async def send(**state: bool) -> int:
            payload = self.live_payload(machine, cycle, options, **state)
            payload["data"]["tag"] = tag
            # Gleiche Sperre wie beim Entfernen: das des abgelösten Probelaufs darf den neuen nicht überholen
            async with self._locks.setdefault(tag, asyncio.Lock()):
                return await async_send(self.hass, targets, payload)

        async def run() -> None:
            try:
                for _ in range(LIVE_TEST_STEP, LIVE_TEST, LIVE_TEST_STEP):
                    await _sleep(LIVE_TEST_STEP)
                    if self._live_moves(options):
                        await send(update=True)
                await _sleep(LIVE_TEST_STEP)
                await send(update=True, done=True)
                await _sleep(LIVE_TEST_KEEP)
            finally:
                # Auch beim Abbruch: sonst bliebe die Probe auf dem Telefon stehen
                self._background(tag, targets, {"message": "clear_notification", "data": {"tag": tag}})

        if not await send(update=False):
            return False
        task = self.hass.async_create_background_task(run(), f"{DOMAIN} live test")
        self._live_tests[machine.id] = task
        task.add_done_callback(lambda done: self._live_tests.pop(machine.id, None) if self._live_tests.get(machine.id) is done else None)
        return True

    def _live(self, event: str, machine: Machine, cycle: dict[str, Any], options: dict[str, Any]) -> None:
        now, live, tag = dt_util.utcnow(), cycle["live"], self.live_tag(machine.id)
        wanted = options["live"] and bool(options["live_recipients"]) and not options["paused"]

        def end() -> None:
            cycle["live"] = None
            self.tracker.async_save()
            self._background(tag, live["targets"], {"message": "clear_notification", "data": {"tag": tag}})

        if event in ("start", "resume") or (event == "tick" and live is None and cycle["phase"] == RUNNING):
            # Steht noch "Fertig" vom vorigen Lauf da, ist auch nach einem Neustart Platz zu machen
            if live is not None and (event != "resume" or live["until"]):
                end()
                live = None
            if wanted and live is None:
                targets = list(options["live_recipients"])
                cycle["live"] = {"targets": targets, "at": now.isoformat(), "end": cycle["end"], "until": None, "gone": []}
                self.tracker.async_save()
                self._background(tag, targets, self.live_payload(machine, cycle, options, update=False))
            return
        if live is None:
            return
        # Weggewischt gilt je Telefon für diesen Lauf; der Eintrag bleibt, sonst startete der Takt sie neu
        targets = [target for target in live["targets"] if target not in live["gone"]]
        if not wanted or event in ("acknowledged", "aborted"):
            end()
        elif event in ("done", "ended"):
            if options["live_keep"] == "0" or event == "ended":
                end()
                return
            minutes = options["live_minutes"] if options["live_keep"] == "for" else 240
            live.update(at=now.isoformat(), until=(now + timedelta(minutes=minutes)).isoformat())
            self.tracker.async_save()
            if live["gone"]:
                # Wer in einer ruhenden Gruppe nicht gewischt hat, sähe sonst stundenlang den letzten Stand. Entfernen startet nirgends etwas neu
                self._background(tag, live["gone"], {"message": "clear_notification", "data": {"tag": tag}})
            self._background(tag, targets, self.live_payload(machine, cycle, options, update=True, done=True))
        elif event in ("tick", "update"):
            if live["until"]:
                if now >= parse(live["until"]):
                    end()
                return
            if cycle["phase"] != RUNNING:
                end()
                return
            due = now - parse(live["at"]) >= timedelta(seconds=LIVE_INTERVAL)
            if live["end"] != cycle["end"] or (event == "tick" and due and self._live_moves(options) and cycle["end"] and (options["live_line"] == "left" or self._moved(cycle, live, now))):
                live.update(at=now.isoformat(), end=cycle["end"])
                self.tracker.async_save()
                self._background(tag, targets, self.live_payload(machine, cycle, options, update=True))

    @staticmethod
    def _recipients(targets: list[str], phones: set[str]) -> set[str]:
        """Welche Empfänger ruhen, wenn auf diesen Telefonen weggewischt wurde? Welche eine Gruppe enthält, ist nicht bekannt: sie ruhen für diesen Lauf ganz."""
        return phones & set(targets) or {target for target in targets if not target.startswith(PHONE)}

    def _rest(self, live: dict[str, Any], gone: set[str]) -> None:
        if gone - set(live["gone"]):
            live["gone"] = [target for target in live["targets"] if target in live["gone"] or target in gone]
            self.tracker.async_save()

    @staticmethod
    def _moved(cycle: dict[str, Any], live: dict[str, Any], now: datetime) -> bool:
        """Ist der Balken seit dem letzten Senden um mindestens 5 % gewachsen? Häufigere Updates bremst iOS aus."""
        start, end = parse(cycle["start"]), parse(cycle["end"])
        return start is not None and end is not None and start < now < end and (now - parse(live["at"])) / (end - start) >= 0.05

    # ----- Rückmeldungen der Telefone -----

    @callback
    def _on_button(self, event: Event) -> None:
        action = event.data.get("action")
        if not isinstance(action, str):
            return
        prefix = next((p for p in (ACK, LATER) if action.startswith(p)), None)
        if prefix is None or (key := action.removeprefix(prefix)) not in self.tracker.machines:
            return
        options = self.settings.device(key)
        targets = {*options["recipients"], *self.routine_targets(key)}
        user = event.context.user_id
        phones = {service for service, owner in phone_owners(self.hass).items() if service in targets and owner == user}
        if not phones and user and any(entry.data.get("user_id") == user for entry in self.hass.config_entries.async_entries("mobile_app")):
            # Wer zu einer Gruppe gehört, ist nicht bekannt: aus ihr zählt jeder Benutzer mit einem angemeldeten Telefon
            phones = {target for target in targets if not target.startswith(PHONE)}
        if not phones:
            _LOGGER.warning("A notification button was ignored: its user is not one of the recipients")
            return
        if prefix == ACK:
            self.tracker.async_acknowledge(key)
            return
        cycle = self.tracker.cycles[key]
        if cycle["phase"] in (CREASING, DONE):
            at = (dt_util.utcnow() + timedelta(minutes=options["remind_minutes"])).isoformat()
            general = phones & set(options["recipients"]) - self.decided_by_routine(key, "remind") if options["push"] else set()
            if general:
                cycle["remind"] = {"at": at, "count": (cycle["remind"] or {}).get("count", 0), "asked": True}
            if others := phones - general:
                # Dort schweigt die allgemeine Meldung, etwa weil die gedrückte von einer Routine kam
                cycle["later"] = {"at": at, "targets": sorted({*others, *(cycle["later"] or {}).get("targets", ())})}
            cycle["seen"] = []  # ausdrücklich gewünscht: ein früherer Besuch zählt nicht mehr
            self.tracker.async_save()

    @callback
    def _on_dismissed(self, event: Event) -> None:
        data = event.data.get("data")
        tag = event.data.get("tag") or (data.get("tag") if isinstance(data, dict) else None)
        for key, cycle in self.tracker.cycles.items():
            live = cycle["live"]
            # Kurz nach eigenem Senden ist es unser Ersetzen, kein Wegwischen
            if live and tag == self.live_tag(key) and dt_util.utcnow() - parse(live["at"]) > timedelta(seconds=5):
                owners, user = phone_owners(self.hass), event.context.user_id
                self._rest(live, self._recipients(live["targets"], {phone for phone, owner in owners.items() if user and owner == user}))

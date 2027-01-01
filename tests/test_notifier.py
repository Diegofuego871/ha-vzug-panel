"""Pushmeldung, Erinnerungen, Ruhezeit, Knöpfe und Live-Aktivität."""

from __future__ import annotations

import asyncio
import re
from datetime import timedelta
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.notifier import in_window
from custom_components.vzug_panel.settings import DEVICE, ROUTINE

from .common import Appliance, advance, record

PHONE = "notify.mobile_app_ben"


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    await hass.config.async_update(time_zone="Europe/Zurich", language="de", country="CH")
    freezer.move_to("2026-12-23T08:00:00+00:00")
    MockConfigEntry(domain="mobile_app", data={"device_name": "Ben", "user_id": "ben"}).add_to_hass(hass)
    machine = Appliance(hass)
    machine.sent = record(hass, "notify", "mobile_app_ben")
    await setup()
    await machine.note("Programm 30°C beendet")
    await machine.standby()
    return machine


async def options(hass: HomeAssistant, machine: Appliance, **values: Any) -> None:
    await hass.data[DATA_MANAGER].settings.async_save_device(machine.id, DEVICE(values))


async def finish(hass: HomeAssistant, machine: Appliance, freezer) -> None:
    await machine.run(10)
    await advance(hass, freezer, 600)
    await machine.note()
    await machine.standby()
    await advance(hass, freezer, 1)


def shown(machine: Appliance) -> list[str]:
    return [call["message"] for call in machine.sent if call["message"] != "clear_notification"]


async def test_nothing_without_settings(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await finish(hass, washer, freezer)
    assert washer.sent == []


async def test_push(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, push=True, recipients=[PHONE, "notify.weg"])
    await finish(hass, washer, freezer)
    assert shown(washer) == ["Die Wäsche ist fertig. 40°C Buntwäsche, 0.4 kWh, 102 l."]
    data = washer.sent[-1]["data"]
    assert data["url"] == data["clickAction"] == "/vzug-panel" and len(data["tag"]) <= 64 and len(data["actions"]) == 2


@pytest.mark.parametrize(("details", "message"), [
    (None, "Die Wäsche ist fertig. 40°C Buntwäsche, 0.4 kWh, 102 l."),
    (["water", "duration", "program"], "Die Wäsche ist fertig. 102 l, 0:10 Std., 40°C Buntwäsche."),
    (["program", "duration"], "Die Wäsche ist fertig. 40°C Buntwäsche, 0:10 Std."),
    (["time"], "Die Wäsche ist fertig. 09:10 Uhr."),
    ([], "Die Wäsche ist fertig."),
])
async def test_chosen_details(hass: HomeAssistant, washer: Appliance, freezer, details: list[str] | None, message: str) -> None:
    """Welche Details in der Meldung stehen und in welcher Reihenfolge, auch in einer Routine ohne eigenen Text."""
    values = {} if details is None else {"push_details": details}
    await options(hass, washer, push=True, recipients=[PHONE], **values)
    ben = record(hass, "notify", "familie")
    await hass.data[DATA_MANAGER].settings.async_save_routine(ROUTINE({"name": "x", "device_id": washer.id, "event": "done", "steps": [{"type": "push", "targets": ["notify.familie"]}]}), 0)
    await finish(hass, washer, freezer)
    assert shown(washer) == [message] == [call["message"] for call in ben]


async def test_missing_details_are_left_out(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Ohne beobachteten Beginn keine Dauer, ohne Meldung des Geräts kein Verbrauch: der wäre jener des vorigen Programms."""
    await options(hass, washer, push=True, recipients=[PHONE], push_details=["duration", "energy", "water", "program"])
    await washer.run(10)
    washer.cycle["start_known"] = False
    await advance(hass, freezer, 600)
    await washer.standby()
    await advance(hass, freezer, 180)
    assert shown(washer) == ["Die Wäsche ist fertig. 40°C Buntwäsche."]
    for bad in (["cost"], ["water", "water"], "water"):
        with pytest.raises(vol.Invalid):
            DEVICE({"push_details": bad})


async def test_own_name(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Der Anzeigename steht in jeder Meldung, auch im Test mit dem Entwurf. Home Assistant behält seinen."""
    await options(hass, washer, name=" Waschturm unten ", push=True, recipients=[PHONE], live=True, live_recipients=[PHONE], live_keep="0")
    await finish(hass, washer, freezer)
    titles = {call["title"] for call in washer.sent if call["message"] != "clear_notification"}
    assert titles == {"Waschturm unten"} and len(shown(washer)) > 1
    notifier = hass.data[DATA_MANAGER].notifier
    machine = hass.data[DATA_MANAGER].tracker.machines[washer.id]
    assert notifier.push_payload(machine, "x", options=DEVICE({"name": "Entwurf"}))["title"] == "Entwurf"
    assert notifier.push_payload(machine, "x", options=DEVICE({}))["title"] == "Waschmaschine"
    assert dr.async_get(hass).async_get(washer.id).name_by_user is None


async def test_paused(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, push=True, recipients=[PHONE], live=True, live_recipients=[PHONE], paused=True)
    await finish(hass, washer, freezer)
    assert shown(washer) == []


@pytest.mark.parametrize(("values", "count"), [({}, 3), ({"remind_times": 1}, 1), ({"remind_times": 5}, 5)])
async def test_reminders_stop_after_the_chosen_number(hass: HomeAssistant, washer: Appliance, freezer, values: dict[str, int], count: int) -> None:
    await options(hass, washer, push=True, recipients=[PHONE], remind=True, remind_minutes=30, **values)
    await finish(hass, washer, freezer)
    await advance(hass, freezer, 4 * 3600)
    assert shown(washer)[1:] == ["Wartet noch aufs Ausräumen."] * count
    for bad in (0, 101, "3"):
        with pytest.raises(vol.Invalid):
            DEVICE({"remind_times": bad})


@pytest.mark.parametrize("minutes", [1, 2, 7])
async def test_short_reminders_come_on_time(hass: HomeAssistant, washer: Appliance, freezer, minutes: int) -> None:
    """Jede Zeit ab einer Minute ist wählbar und kommt höchstens einen Takt zu spät."""
    await options(hass, washer, push=True, recipients=[PHONE], remind=True, remind_minutes=minutes, remind_times=3)
    await washer.run(5)
    await advance(hass, freezer, 90)  # das Ende fällt nicht auf eine volle Minute
    await washer.note()
    await washer.standby()
    await hass.async_block_till_done(wait_background_tasks=True)
    count, last = len(shown(washer)), dt_util.parse_datetime(washer.cycle["finished"])
    for _ in range(3):
        while len(shown(washer)) == count:
            await advance(hass, freezer, 5)
            assert (dt_util.utcnow() - last).total_seconds() < minutes * 60 + 20
        assert (dt_util.utcnow() - last).total_seconds() >= minutes * 60
        count, last = count + 1, dt_util.utcnow()


async def test_finished_stays_as_long_as_chosen(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE], live_keep="for", live_minutes=2)
    await finish(hass, washer, freezer)
    assert washer.cycle["live"]
    await advance(hass, freezer, 60)
    assert washer.cycle["live"]
    await advance(hass, freezer, 80)
    assert not washer.cycle["live"] and washer.sent[-1]["message"] == "clear_notification"
    # Bis 0.5.0 gab es nur feste 10 Minuten
    old = DEVICE({"live_keep": "10"})
    assert (old["live_keep"], old["live_minutes"]) == ("for", 10)


async def test_buttons(hass: HomeAssistant, washer: Appliance, freezer, caplog: pytest.LogCaptureFixture) -> None:
    async def press(action: str, user: str) -> None:
        hass.bus.async_fire("mobile_app_notification_action", {"action": f"VZUG_PANEL_{action}_{washer.id}"}, context=Context(user_id=user))
        await hass.async_block_till_done(wait_background_tasks=True)

    await options(hass, washer, push=True, recipients=[PHONE], remind_minutes=15)
    await finish(hass, washer, freezer)
    await press("LATER", "ben")
    await advance(hass, freezer, 16 * 60)
    assert len(shown(washer)) == 2
    # Das Ereignis kann jedes angemeldete Telefon feuern: ein fremder Benutzer bewirkt nichts
    await press("ACK", "fremd")
    assert washer.cycle["phase"] == "done" and "not one of the recipients" in caplog.text
    await press("ACK", "ben")
    assert washer.cycle["phase"] == "idle" and washer.sent[-1]["message"] == "clear_notification"


async def test_ambiguous_phone_name_counts_for_nobody(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    MockConfigEntry(domain="mobile_app", data={"device_name": "ben", "user_id": "fremd"}).add_to_hass(hass)
    await options(hass, washer, push=True, recipients=[PHONE])
    await finish(hass, washer, freezer)
    for user in ("ben", "fremd"):
        hass.bus.async_fire("mobile_app_notification_action", {"action": f"VZUG_PANEL_ACK_{washer.id}"}, context=Context(user_id=user))
    await hass.async_block_till_done()
    assert washer.cycle["phase"] == "done"


async def test_android_channels(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Android regelt Ton und Anzeige je Kanal. Ohne Angabe landet alles bei "Allgemein", zusammen mit den übrigen Meldungen von Home Assistant."""
    await options(hass, washer, push=True, recipients=[PHONE], live=True, live_recipients=[PHONE])
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    found = {(call["data"]["tag"].startswith("vzug_live_"), call["data"]["channel"]) for call in washer.sent if call["message"] != "clear_notification"}
    assert found == {(True, "V-ZUG Panel Live"), (False, "V-ZUG Panel")}


@pytest.mark.parametrize("by_routine", [False, True])
async def test_buttons_in_a_group(hass: HomeAssistant, washer: Appliance, freezer, by_routine: bool) -> None:
    """Wer zu einer Gruppe gehört, sagt Home Assistant nicht: aus ihr zählt jeder Benutzer mit einem angemeldeten Telefon."""
    got: list[dict[str, Any]] = []
    hass.services.async_register("notify", "familie", lambda call: got.append(dict(call.data)))

    async def press(action: str, user: str | None) -> None:
        hass.bus.async_fire("mobile_app_notification_action", {"action": f"VZUG_PANEL_{action}_{washer.id}"}, context=Context(user_id=user))
        await hass.async_block_till_done(wait_background_tasks=True)

    def said() -> list[str]:
        return [call["message"] for call in got if call["message"] != "clear_notification"]

    await options(hass, washer, push=not by_routine, recipients=[] if by_routine else ["notify.familie"], remind_minutes=15)
    if by_routine:
        settings = hass.data[DATA_MANAGER].settings
        await settings.async_save_routine(ROUTINE({"name": "Fertig", "device_id": washer.id, "event": "done", "steps": [{"type": "push", "targets": ["notify.familie"]}]}), settings.rev)
    await finish(hass, washer, freezer)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(said()) == 1
    for user in ("fremd", None):  # ohne Telefon in Home Assistant
        await press("ACK", user)
        assert washer.cycle["phase"] == "done"
    await press("LATER", "ben")
    await advance(hass, freezer, 16 * 60)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(said()) == 2
    await press("ACK", "ben")
    assert washer.cycle["phase"] == "idle" and got[-1]["message"] == "clear_notification"
    await advance(hass, freezer, 3600)
    assert len(said()) == 2


async def test_quiet_time_delivers_later(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    # Ortszeit 9 Uhr (UTC+1)
    await options(hass, washer, push=True, recipients=[PHONE], quiet=True, quiet_from="09:00", quiet_to="10:00", remind=True, remind_minutes=30)
    await finish(hass, washer, freezer)
    assert shown(washer) == []
    await advance(hass, freezer, 49 * 60)
    assert shown(washer) == []
    await advance(hass, freezer, 3 * 60)
    assert len(shown(washer)) == 1
    await advance(hass, freezer, 31 * 60)
    assert len(shown(washer)) == 2


def test_window() -> None:
    at = dt_util.parse_datetime
    assert in_window(at("2026-12-23T23:00:00+01:00"), "22:00", "07:00") and in_window(at("2026-12-23T06:59:00+01:00"), "22:00", "07:00")
    assert not in_window(at("2026-12-23T07:00:00+01:00"), "22:00", "07:00") and not in_window(at("2026-12-23T12:00:00+01:00"), "13:00", "14:00")


async def test_live_activity(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE])
    await washer.run(60)
    await hass.async_block_till_done(wait_background_tasks=True)
    start = washer.sent[0]
    end = dt_util.parse_datetime(washer.cycle["end"])
    assert start["title"] == "Waschmaschine" and start["message"] == "40°C Buntwäsche · Fertig um 10:00"
    assert start["data"]["live_update"] is True and start["data"]["chronometer"] is True and start["data"]["when"] == int(end.timestamp())
    assert (start["data"]["progress"], start["data"]["progress_max"]) == (0, 100) and "silent" not in start["data"]
    # Das iPhone zeigt neben dem Countdown keinen Text: die Endzeit steht rechts, statt der Prozente
    assert start["data"]["critical_text"] == "ca. 10:00"
    await advance(hass, freezer, 3600)
    # Der Balken wächst in Schritten von mindestens 5 %, nicht jede Minute
    updates = washer.sent[1:]
    assert 10 <= len(updates) <= 20 and all(call["data"]["silent"] and call["data"]["tag"] == start["data"]["tag"] for call in updates)
    washer.sent.clear()
    await washer.note()
    await advance(hass, freezer, 1)
    assert washer.sent[0]["message"] == "Bereit zum Ausräumen" and "chronometer" not in washer.sent[0]["data"]
    await advance(hass, freezer, 11 * 60)
    assert [call["message"] for call in washer.sent[1:]] == ["clear_notification"]
    assert washer.cycle["live"] is None


async def test_live_time_only_needs_no_updates(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE], live_bar="none", live_keep="0")
    await washer.run(60)
    await advance(hass, freezer, 3000)
    assert len(washer.sent) == 1 and "progress" not in washer.sent[0]["data"]
    # Neues Ende: der Countdown und die Endzeit werden nachgestellt
    end = dt_util.utcnow() + timedelta(minutes=40)
    await washer.set(program_end=end)
    await advance(hass, freezer, 1)
    assert len(washer.sent) == 2
    assert washer.sent[0]["data"]["critical_text"] == "ca. 10:00" and washer.sent[1]["data"]["critical_text"] == f"ca. {dt_util.as_local(end):%H:%M}"
    await washer.note()
    await advance(hass, freezer, 1)
    assert washer.sent[-1]["message"] == "clear_notification"


@pytest.mark.parametrize(
    ("chosen", "critical", "message", "countdown", "bar"),
    [
        ({}, "ca. 10:00", "40°C Buntwäsche · Fertig um 10:00", True, (50, None)),
        ({"live_side": "percent"}, "50%", "40°C Buntwäsche · 50% · Fertig um 10:00", True, (50, None)),
        ({"live_side": "both", "live_bar": "drain"}, "50% · 10:00", "40°C Buntwäsche · 50% · Fertig um 10:00", True, (50, "decreasing")),
        ({"live_side": "percent", "live_line": "text", "live_bar": "none"}, "50%", "40°C Buntwäsche · Fertig um 10:00", False, None),
        ({"live_line": "left"}, "ca. 10:00", "40°C Buntwäsche · noch 30 Min.", False, (50, None)),
        ({"live_line": "left", "live_bar": "none"}, "ca. 10:00", "40°C Buntwäsche · noch 30 Min.", False, None),
        ({"live_line": "program", "live_side": "percent"}, "50%", "40°C Buntwäsche", False, (50, None)),
    ],
)
async def test_live_as_chosen(hass: HomeAssistant, washer: Appliance, freezer, chosen, critical, message, countdown, bar) -> None:
    """Auf dem iPhone verdeckt der Countdown den Text; Android zeigt ihn immer und hat keine Stelle oben rechts, darum stehen die Prozente auch darin."""
    await options(hass, washer, live=True, live_recipients=[PHONE], **chosen)
    await washer.run(60)
    await advance(hass, freezer, 1800)
    await hass.async_block_till_done(wait_background_tasks=True)
    machine = hass.data[DATA_MANAGER].tracker.machines[washer.id]
    notifier = hass.data[DATA_MANAGER].notifier
    chosen = hass.data[DATA_MANAGER].settings.device(washer.id)
    sent = notifier.live_payload(machine, washer.cycle, chosen, update=True)
    data = sent["data"]
    assert (data["critical_text"], sent["message"], data.get("chronometer", False), "when" in data) == (critical, message, countdown, countdown)
    assert (None if "progress" not in data else (data["progress"], data.get("progress_bar_direction"))) == bar
    # Prozente brauchen Aktualisierungen, auch ohne Balken
    assert len(washer.sent) > 3
    done = notifier.live_payload(machine, washer.cycle, chosen, update=True, done=True)
    # Ausdrücklich leer: ohne die Angabe schriebe das iPhone "100%" hin
    assert (done["message"], done["data"]["critical_text"]) == ("Bereit zum Ausräumen", "") and ("progress" in done["data"]) is (bar is not None)


async def test_live_time_left_stays_close(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Als Text läuft die Restzeit nicht von selbst: sie kommt alle paar Minuten neu, auch bei langen Programmen und ohne Balken."""
    await options(hass, washer, live=True, live_recipients=[PHONE], live_line="left", live_bar="none")
    await washer.run(180)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert washer.sent[0]["message"] == "40°C Buntwäsche · noch 3:00 Std."
    worst = 0
    for minute in range(1, 175):
        await advance(hass, freezer, 60)
        await hass.async_block_till_done(wait_background_tasks=True)
        hours, minutes = re.search(r"noch (?:(\d+):)?(\d+) ", washer.sent[-1]["message"]).groups()
        worst = max(worst, int(hours or 0) * 60 + int(minutes) - (180 - minute))
    assert worst <= 5 and len(washer.sent) <= 180 / 4 + 1


async def test_live_without_known_program(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE], live_line="program")
    await washer.run(60)
    await hass.async_block_till_done(wait_background_tasks=True)
    manager = hass.data[DATA_MANAGER]
    cycle, chosen, machine = {**washer.cycle, "program": None}, manager.settings.device(washer.id), manager.tracker.machines[washer.id]
    assert manager.notifier.live_payload(machine, cycle, chosen, update=True)["message"] == "Läuft"
    assert manager.notifier.live_payload(machine, cycle, {**chosen, "live_line": "left"}, update=True)["message"] == "noch 1:00 Std."
    # Das iPhone zeigt höchstens zwei Zeilen: ein langer Name darf die Restzeit nicht verdrängen
    long = {**washer.cycle, "program": "Baumwolle Eco 40-60 mit Vorwäsche und Dampf"}
    assert manager.notifier.live_payload(machine, long, {**chosen, "live_line": "left"}, update=True)["message"] == "Baumwolle Eco 40-60 mit… · noch 1:00 Std."
    assert manager.notifier.live_payload(machine, long, chosen, update=True)["message"] == long["program"]
    assert manager.notifier.live_payload(machine, {**washer.cycle, "end": None}, chosen, update=True)["message"] == "40°C Buntwäsche"


async def test_live_background(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Die Karte in der Farbe des Geräts bleibt dunkel, Symbol und Balken heben sich davon ab. Ohne Wahl bestimmt das Telefon."""
    await washer.run(60)
    manager = hass.data[DATA_MANAGER]
    payload = lambda done=False, **values: manager.notifier.live_payload(manager.tracker.machines[washer.id], washer.cycle, DEVICE({"color": "#2563eb", **values}), update=False, done=done)["data"]  # noqa: E731
    assert "background_color" not in payload() and payload()["notification_icon_color"] == "#2563eb"
    tinted = payload(live_back="color")
    assert (tinted["background_color"], tinted["notification_icon_color"], tinted["color"]) == ("#152e64", "#5c8af0", "#2563eb")
    # Läuft und fertig sind getrennt wählbar
    only_done = {"live_back": "plain", "live_back_done": "color"}
    assert "background_color" not in payload(**only_done) and payload(done=True, **only_done)["background_color"] == "#152e64"
    only_run = {"live_back": "color", "live_back_done": "plain"}
    assert payload(**only_run)["background_color"] == "#152e64" and "background_color" not in payload(done=True, **only_run)


def test_live_choice_of_earlier_versions() -> None:
    """Bis 1.0.7 gab es nur "Balken und Restzeit" oder "Nur Restzeit"."""
    assert DEVICE({"live_style": "time"}) == DEVICE({"live_bar": "none"}) and DEVICE({"live_style": "bar"}) == DEVICE({})
    with pytest.raises(vol.Invalid):
        DEVICE({"live_style": "erfunden"})
    # In 1.0.8 galt ein Hintergrund für beides
    assert DEVICE({"live_back": "color"})["live_back_done"] == "color" and DEVICE({})["live_back_done"] == "plain"


@pytest.mark.parametrize("event", ["mobile_app_notification_cleared", "mobile_app_live_activity_dismissed"])
async def test_live_swiped_away(hass: HomeAssistant, washer: Appliance, freezer, event: str) -> None:
    """Das zweite Ereignis sendet Home Assistant 2026.12 noch nicht: bis dahin bleibt das Wegwischen auf dem iPhone unbemerkt."""
    await options(hass, washer, live=True, live_recipients=[PHONE])
    await washer.run(30)
    await advance(hass, freezer, 60)
    hass.bus.async_fire(event, {"tag": washer.sent[0]["data"]["tag"]}, context=Context(user_id="ben"))
    await advance(hass, freezer, 900)
    assert len(washer.sent) == 1
    await washer.note()
    await washer.standby()
    washer.sent.clear()
    await washer.run(30)
    await advance(hass, freezer, 1)
    assert [call["message"] for call in washer.sent][-1].endswith("Fertig um 09:46")


async def test_live_swiped_away_on_one_of_two_phones(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    MockConfigEntry(domain="mobile_app", data={"device_name": "Anna", "user_id": "anna"}).add_to_hass(hass)
    anna = record(hass, "notify", "mobile_app_anna")
    await options(hass, washer, live=True, live_recipients=[PHONE, "notify.mobile_app_anna"], live_keep="0")
    await washer.run(30)
    await advance(hass, freezer, 60)
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": washer.sent[0]["data"]["tag"]}, context=Context(user_id="ben"))
    await advance(hass, freezer, 900)
    assert len(washer.sent) == 1 and len(anna) > 1
    await washer.note()
    await advance(hass, freezer, 1)
    assert anna[-1]["message"] == "clear_notification"


async def test_live_swiped_away_in_a_group(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Wer zu einer Gruppe gehört, sagt Home Assistant nicht: wischt jemand daraus, ruht sie ganz. Ein einzeln gewähltes Telefon läuft weiter. Entfernt wird überall."""
    family = record(hass, "notify", "familie")
    await options(hass, washer, live=True, live_recipients=["notify.familie", PHONE], live_keep="0")
    await washer.run(30)
    await advance(hass, freezer, 300)
    assert len(family) == len(washer.sent) > 1
    before, alone = len(family), len(washer.sent)
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": family[0]["data"]["tag"]}, context=Context(user_id="anna"))
    await advance(hass, freezer, 900)
    assert len(family) == before and len(washer.sent) > alone
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 1)
    assert family[-1]["message"] == "clear_notification" and len(family) == before + 1
    await washer.run(30)
    await advance(hass, freezer, 1)
    assert family[-1]["data"]["live_update"] is True


async def test_live_of_a_resting_group_does_not_outlive_the_run(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Jemand aus der Gruppe hat weggewischt. Bei den anderen steht die Anzeige noch: nach dem Ende bliebe sie sonst stundenlang mit altem Balken und "0:00" stehen."""
    family = record(hass, "notify", "familie")
    await options(hass, washer, live=True, live_recipients=["notify.familie", PHONE], live_keep="ack")
    await washer.run(30)
    await advance(hass, freezer, 300)
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": family[0]["data"]["tag"]}, context=Context(user_id="anna"))
    await advance(hass, freezer, 900)
    before = len(family)
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 1)
    assert [call["message"] for call in family[before:]] == ["clear_notification"]
    # Das einzeln gewählte Telefon zeigt wie gewohnt das Ende
    assert washer.sent[-1]["message"] == "Bereit zum Ausräumen"


async def test_live_ends_with_abort(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE])
    await washer.run(60)
    await washer.standby()
    await advance(hass, freezer, 180)
    assert washer.sent[-1]["message"] == "clear_notification"


@pytest.mark.parametrize(("old", "new", "count"), [("off", "on", 0), ("unavailable", "on", 3), ("on", "off", 3)])
async def test_no_reminder_after_a_visit(hass: HomeAssistant, washer: Appliance, freezer, old: str, new: str, count: int) -> None:
    """Tür geöffnet oder Bewegung nach dem Ende: jemand war da. Die Rückkehr eines Melders nach einem Ausfall zählt nicht."""
    door = "binary_sensor.waschkueche"
    await options(hass, washer, push=True, recipients=[PHONE], remind=True, remind_minutes=30, remind_unless=[door])
    hass.states.async_set(door, "off")
    hass.states.async_set(door, "on")  # vor dem Ende: zählt nicht
    hass.states.async_set(door, old)
    await finish(hass, washer, freezer)
    hass.states.async_set(door, new)
    await advance(hass, freezer, 3 * 3600)
    assert len(shown(washer)[1:]) == count


async def test_chosen_sensor_ends_everything(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Wie der Tipp auf "Ausgeräumt": Fertig-Meldung und Live-Aktivität verschwinden, keine Erinnerung mehr."""
    door = "binary_sensor.maschinentuer"
    await options(hass, washer, push=True, recipients=[PHONE], remind=True, remind_minutes=30, live=True, live_recipients=[PHONE], live_keep="ack", unloaded_by=[door])
    hass.states.async_set(door, "off")
    await finish(hass, washer, freezer)
    await advance(hass, freezer, 60)
    before = len(washer.sent)
    hass.states.async_set(door, "on")
    await advance(hass, freezer, 1)
    manager = hass.data[DATA_MANAGER]
    assert {sent["data"]["tag"] for sent in washer.sent[before:] if sent["message"] == "clear_notification"} == {manager.notifier.push_tag(washer.id), manager.notifier.live_tag(washer.id)}
    before = len(washer.sent)
    await advance(hass, freezer, 3 * 3600)
    assert len(washer.sent) == before


async def test_routine_decides_for_its_phone(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Ist die Bedingung der Routine nicht erfüllt, kommt auch die allgemeine Meldung nicht."""
    settings = hass.data[DATA_MANAGER].settings
    others = record(hass, "notify", "mobile_app_anna")
    await options(hass, washer, push=True, recipients=[PHONE, "notify.mobile_app_anna"])
    routine = {"name": "x", "device_id": washer.id, "event": "done", "conditions": [{"type": "state", "entity_id": "input_boolean.melden", "state": "on"}], "steps": [{"type": "push", "targets": [PHONE]}]}
    await settings.async_save_routine(ROUTINE(routine), 0)
    await finish(hass, washer, freezer)
    assert shown(washer) == [] and [call["message"] for call in others][-1].startswith("Die Wäsche ist fertig.")
    hass.states.async_set("input_boolean.melden", "on")
    await finish(hass, washer, freezer)
    assert len(shown(washer)) == 1


# ----- Farbe und Restlaufzeit anderer Geräte -----


async def test_icon_in_the_color_of_the_appliance(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """iOS: weisses Symbol auf einem Kreis in `color`. Android färbt mit `color` das kleine Symbol."""
    await options(hass, washer, push=True, recipients=[PHONE], color="#db2777", remind=True)
    await finish(hass, washer, freezer)
    await advance(hass, freezer, 1900)
    pushes = [call["data"] for call in washer.sent if call["message"] != "clear_notification"]
    assert len(pushes) == 2
    assert {(data["notification_icon"], data["notification_icon_color"], data["color"]) for data in pushes} == {("mdi:washing-machine", "#ffffff", "#db2777")}


@pytest.fixture
async def others(hass: HomeAssistant, washer: Appliance) -> tuple[Appliance, Appliance]:
    """Tumbler und Geschirrspüler laufen noch, wenn die Waschmaschine in 10 Minuten fertig wird."""
    dryer, dish = Appliance(hass, "Tumbler", "AdoraDry V4000"), Appliance(hass, "Geschirrspüler", "AdoraDish V6000")
    for machine, minutes in ((dish, 95), (dryer, 35)):
        await machine.setup()
        await machine.standby()
        await machine.run(minutes)
    return dryer, dish


DONE_TEXT = "Die Wäsche ist fertig. 40°C Buntwäsche, 0.4 kWh, 102 l."


@pytest.mark.parametrize(
    ("values", "lines"),
    [
        ({}, []),
        ({"others": True}, ["Tumbler: noch 25 Min. (09:35)", "Geschirrspüler: noch 1:25 Std. (10:35)"]),
        ({"others": True, "others_all": False, "others_devices": ["dish"]}, ["Geschirrspüler: noch 1:25 Std. (10:35)"]),
        ({"others": True, "others_all": False}, []),
    ],
)
async def test_time_left_of_other_appliances(hass: HomeAssistant, washer: Appliance, others, freezer, values: dict[str, Any], lines: list[str]) -> None:
    if "others_devices" in values:
        values = {**values, "others_devices": [others[1].id]}
    await options(hass, washer, push=True, recipients=[PHONE], remind=True, **values)
    await finish(hass, washer, freezer)
    assert shown(washer) == ["\n".join([DONE_TEXT, *lines])]
    await advance(hass, freezer, 1900)
    assert shown(washer)[1:] == ["Wartet noch aufs Ausräumen."]


async def test_time_left_is_that_of_the_moment_of_sending(hass: HomeAssistant, washer: Appliance, others, freezer) -> None:
    """In der Ruhezeit kommt die Meldung später: es zählt, was dann noch läuft. Über das angesagte Ende hinaus steht keine Zahl mehr da."""
    await options(hass, washer, push=True, recipients=[PHONE], others=True, quiet=True, quiet_from="08:00", quiet_to="10:00")
    await finish(hass, washer, freezer)
    assert shown(washer) == []
    await advance(hass, freezer, 51 * 60)
    assert shown(washer) == [f"{DONE_TEXT}\nGeschirrspüler: noch 35 Min. (10:35)\nTumbler: läuft noch"]


async def test_time_left_not_of_an_appliance_out_of_reach(hass: HomeAssistant, washer: Appliance, others, freezer) -> None:
    """Am Wandschalter aus und über das angesagte Ende hinaus: "läuft noch" wäre erfunden. Ein Ende in der Zukunft gilt weiter."""
    await options(hass, washer, push=True, recipients=[PHONE], others=True)
    for other in others:
        await other.set(program="unavailable")
    await advance(hass, freezer, 40 * 60)
    await finish(hass, washer, freezer)
    assert shown(washer) == [f"{DONE_TEXT}\nGeschirrspüler: noch 45 Min. (10:35)"]


@pytest.mark.parametrize(("event", "first"), [("done", DONE_TEXT), ("start", "Gestartet.")])
async def test_time_left_in_a_routine(hass: HomeAssistant, washer: Appliance, others, freezer, event: str, first: str) -> None:
    """Die Einstellung gilt für jede Fertig-Meldung des Geräts, auch aus Routinen; für andere Ereignisse nicht."""
    await options(hass, washer, others=True)
    step = {"type": "push", "targets": [PHONE]}
    await hass.data[DATA_MANAGER].settings.async_save_routine(ROUTINE({"name": "x", "device_id": washer.id, "event": event, "steps": [step]}), 0)
    await finish(hass, washer, freezer)
    lines = ["Tumbler: noch 25 Min. (09:35)", "Geschirrspüler: noch 1:25 Std. (10:35)"] if event == "done" else []
    assert shown(washer) == ["\n".join([first, *lines])]


async def test_chosen_symbol(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Das gewählte Symbol steht in der Meldung und in der Live-Aktivität; sonst entscheidet die Art des Geräts."""
    await options(hass, washer, push=True, recipients=[PHONE], live=True, live_recipients=[PHONE], symbol="tshirt-crew")
    await finish(hass, washer, freezer)
    assert {call["data"]["notification_icon"] for call in washer.sent if call["message"] != "clear_notification"} == {"mdi:tshirt-crew"}
    with pytest.raises(vol.Invalid):
        DEVICE({"symbol": "erfunden"})


async def test_live_trial_run(hass: HomeAssistant, washer: Appliance, freezer, monkeypatch) -> None:
    """30 Sekunden mit dem Entwurf, dann "Fertig", dann weg. Der echte Lauf und seine Live-Aktivität bleiben unberührt."""

    async def sleep(seconds: float) -> None:
        freezer.tick(seconds)

    monkeypatch.setattr("custom_components.vzug_panel.notifier._sleep", sleep)
    notifier, before = hass.data[DATA_MANAGER].notifier, dict(washer.cycle)
    machine = hass.data[DATA_MANAGER].tracker.machines[washer.id]
    draft = DEVICE({"live_recipients": [PHONE], "color": "#db2777", "symbol": "hanger"})
    assert await notifier.async_test_live(machine, draft)
    await hass.async_block_till_done(wait_background_tasks=True)
    *run, done, clear = washer.sent
    assert [call["data"]["progress"] for call in run] == [0, 17, 33, 50, 67, 83]
    assert {(call["data"]["color"], call["data"]["notification_icon"]) for call in run} == {("#db2777", "mdi:hanger")} and len({call["data"]["when"] for call in run}) == 1
    assert done["message"] == "Bereit zum Ausräumen" and done["data"]["progress"] == 100 and clear["message"] == "clear_notification"
    assert {call["data"]["tag"] for call in washer.sent} == {f"vzug_live_test_{washer.id}"} and washer.cycle == before
    assert not await notifier.async_test_live(machine, DEVICE({"live_recipients": ["notify.weg"]}))


async def test_live_trial_run_pressed_twice(hass: HomeAssistant, washer: Appliance) -> None:
    """Der zweite Druck löst den ersten ab; beim Entladen bleibt nichts auf dem Telefon stehen."""
    notifier, machine = hass.data[DATA_MANAGER].notifier, hass.data[DATA_MANAGER].tracker.machines[washer.id]
    draft = DEVICE({"live_recipients": [PHONE]})
    assert await notifier.async_test_live(machine, draft) and await notifier.async_test_live(machine, draft)
    assert len(notifier._live_tests) == 1
    await hass.config_entries.async_unload(washer.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not notifier._live_tests and washer.sent[-1]["message"] == "clear_notification"


async def test_live_trial_run_pressed_twice_keeps_the_order(hass: HomeAssistant, washer: Appliance, monkeypatch) -> None:
    """Das Entfernen des ersten Probelaufs braucht länger als der Start des zweiten: es darf ihn nicht überholen."""
    sent, released = [], asyncio.Event()

    async def send(_hass: HomeAssistant, _targets: list[str], payload: dict[str, Any]) -> int:
        if payload["message"] == "clear_notification":
            await released.wait()
        sent.append(payload["message"])
        return 1

    async def sleep(_seconds: float) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr("custom_components.vzug_panel.notifier.async_send", send)
    monkeypatch.setattr("custom_components.vzug_panel.notifier._sleep", sleep)
    notifier, machine = hass.data[DATA_MANAGER].notifier, hass.data[DATA_MANAGER].tracker.machines[washer.id]
    draft = DEVICE({"live_recipients": [PHONE], "live_bar": "none"})
    assert await notifier.async_test_live(machine, draft)
    await asyncio.sleep(0)
    second = hass.async_create_task(notifier.async_test_live(machine, draft))
    for _ in range(5):
        await asyncio.sleep(0)
    released.set()
    assert await second
    assert [message == "clear_notification" for message in sent] == [False, True, False]


# ----- Nach einem Neustart, nach dem Ausschalten -----


async def test_live_activity_of_the_next_run_after_a_restart(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Auf dem Telefon steht noch "Fertig", als Home Assistant neu startet. Inzwischen läuft die nächste Wäsche."""
    await options(hass, washer, live=True, live_recipients=[PHONE], live_keep="ack")
    await finish(hass, washer, freezer)
    assert washer.cycle["live"]["until"]
    await hass.config_entries.async_unload(washer.entry.entry_id)
    washer.sent.clear()
    freezer.tick(300)
    washer.program, washer.end = "60°C", dt_util.utcnow() + timedelta(minutes=90)
    await washer.setup()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] for call in washer.sent] == ["clear_notification", "60°C · Fertig um 10:45"]
    assert washer.cycle["live"]["until"] is None
    await advance(hass, freezer, 5 * 3600)
    assert washer.cycle["phase"] == "running" and washer.cycle["live"]


@pytest.mark.parametrize("again", [False, True])
async def test_reminder_switched_off(hass: HomeAssistant, washer: Appliance, freezer, again: bool) -> None:
    """Aus heisst sofort aus. Wer es vor der nächsten Erinnerung wieder einschaltet, bekommt sie."""
    values = {"push": True, "recipients": [PHONE], "remind_minutes": 30, "remind_times": 3}
    await options(hass, washer, **values, remind=True)
    await finish(hass, washer, freezer)
    await advance(hass, freezer, 31 * 60)
    assert len(shown(washer)) == 2
    await options(hass, washer, **values, remind=False)
    if again:
        await advance(hass, freezer, 5 * 60)
        await options(hass, washer, **values, remind=True)
    await advance(hass, freezer, 40 * 60)
    assert len(shown(washer)) == (3 if again else 2)


async def test_later_counts_without_reminders(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """"Später" ist ein eigener Wunsch: diese eine Erinnerung kommt, auch wenn sie jemand danach ausschaltet."""
    values = {"push": True, "recipients": [PHONE], "remind_minutes": 30}
    await options(hass, washer, **values, remind=True)
    await finish(hass, washer, freezer)
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"VZUG_PANEL_LATER_{washer.id}"}, context=Context(user_id="ben"))
    await hass.async_block_till_done(wait_background_tasks=True)
    await options(hass, washer, **values, remind=False)
    await advance(hass, freezer, 3 * 3600)
    assert len(shown(washer)) == 2

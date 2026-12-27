"""Pushmeldung, Erinnerungen, Ruhezeit, Knöpfe und Live-Aktivität."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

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
    assert washer.sent[0]["message"] == "40°C Buntwäsche · Fertig" and "chronometer" not in washer.sent[0]["data"]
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
    assert done["data"]["critical_text"] == "Fertig" and ("progress" in done["data"]) is (bar is not None)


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


async def test_live_swiped_away(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await options(hass, washer, live=True, live_recipients=[PHONE])
    await washer.run(30)
    await advance(hass, freezer, 60)
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": washer.sent[0]["data"]["tag"]}, context=Context(user_id="ben"))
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


class IPhone:
    """Legt die Kennungen der Live-Aktivitäten ab wie Home Assistant 2026.12: kein Ereignis beim Wegwischen, die Kennung ist einfach weg."""

    def __init__(self, hass: HomeAssistant, name: str, service: str | None = None) -> None:
        self.hass, self.key, self.sent, self.silent = hass, f"webhook-{name}", [], False
        MockConfigEntry(domain="mobile_app", data={"device_name": name, "user_id": name.lower(), "webhook_id": self.key}).add_to_hass(hass)
        hass.data.setdefault("mobile_app", {"live_activity_tokens": {}})
        hass.services.async_register("notify", service or f"mobile_app_{name.lower()}", self.receive)

    @property
    def tokens(self) -> dict[str, Any]:
        return self.hass.data["mobile_app"]["live_activity_tokens"].setdefault(self.key, {})

    async def receive(self, call: Any) -> None:
        self.sent.append(dict(call.data))
        tag = call.data["data"]["tag"]
        if call.data["message"] == "clear_notification":
            self.tokens.pop(tag, None)
        elif call.data["data"].get("live_update") and not self.silent:
            self.tokens.setdefault(tag, {"token": "erfunden", "expires_at": dt_util.utcnow().timestamp() + 8 * 3600})

    def swipe(self) -> None:
        self.tokens.clear()


async def test_live_swiped_away_on_an_iphone(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    phone = IPhone(hass, "Carla")
    await options(hass, washer, live=True, live_recipients=["notify.mobile_app_carla"], push=True, recipients=["notify.mobile_app_carla"])
    await washer.run(60)
    await advance(hass, freezer, 600)
    assert len(phone.sent) > 1
    phone.swipe()
    phone.sent.clear()
    # Ein neues Ende verlangt sofort eine Aktualisierung: unmittelbar davor wird nochmals geprüft
    await washer.set(program_end=dt_util.utcnow() + timedelta(minutes=30))
    await advance(hass, freezer, 900)
    assert phone.sent == [] and washer.cycle["live"]["gone"] == ["notify.mobile_app_carla"]
    # Gemerkt wird es im Lauf, also auch über einen Neustart
    assert await hass.config_entries.async_reload(washer.entry.entry_id)
    await advance(hass, freezer, 600)
    assert phone.sent == []
    # Weggewischt ist nur die Live-Aktivität, die Meldung kommt
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 1)
    assert [call["message"].split(".")[0] for call in phone.sent] == ["Die Wäsche ist fertig"]
    phone.sent.clear()
    await washer.run(30)
    await advance(hass, freezer, 1)
    assert phone.sent[-1]["data"]["live_update"] is True and "silent" not in phone.sent[-1]["data"]
    await advance(hass, freezer, 900)
    assert len(phone.sent) > 3 and washer.cycle["live"]["gone"] == []


@pytest.mark.parametrize("case", ["never seen", "expired", "store missing", "store broken", "store breaks later"])
async def test_missing_token_is_not_always_a_swipe(hass: HomeAssistant, washer: Appliance, freezer, case: str) -> None:
    phone = IPhone(hass, "Carla")
    phone.silent = case == "never seen"
    await options(hass, washer, live=True, live_recipients=["notify.mobile_app_carla"])
    if case in ("store missing", "store broken"):
        phone.silent = True
        hass.data["mobile_app"] = {} if case == "store missing" else {"live_activity_tokens": {phone.key: {f"vzug_live_{washer.id}": "kaputt"}, "x": None}}
        hass.services.async_register("notify", "mobile_app_carla", lambda call: phone.sent.append(dict(call.data)))
    await washer.run(60)
    await advance(hass, freezer, 300)
    if case == "expired":
        for token in phone.tokens.values():
            token["expires_at"] = dt_util.utcnow().timestamp() + 30
        await advance(hass, freezer, 20)
        phone.silent = True
        await advance(hass, freezer, 60)
        phone.swipe()
    if case == "store breaks later":
        hass.data["mobile_app"] = {"live_activity_tokens": None}
        phone.silent = True
    before = len(phone.sent)
    await advance(hass, freezer, 900)
    assert len(phone.sent) > before and washer.cycle["live"]["gone"] == []


async def test_own_removal_is_not_a_swipe(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Ein neuer Lauf entfernt die alte Anzeige und startet eine neue mit derselben Kennung, auch wenn das Telefon langsam ist."""
    phone = IPhone(hass, "Carla")
    await options(hass, washer, live=True, live_recipients=["notify.mobile_app_carla"], live_keep="ack")
    await washer.run(30)
    await advance(hass, freezer, 600)
    await washer.note()
    await washer.standby()
    await advance(hass, freezer, 60)
    release, receive = asyncio.Event(), phone.receive

    async def slow(call: Any) -> None:
        await release.wait()
        await receive(call)

    hass.services.async_register("notify", "mobile_app_carla", slow)
    await washer.run(60)
    for _ in range(3):
        freezer.tick(10)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        await asyncio.sleep(0)
    release.set()
    await advance(hass, freezer, 900)
    assert washer.cycle["live"]["gone"] == [] and phone.sent[-1]["data"]["silent"] is True


async def test_iphone_swipe_counts_for_its_phone_or_group(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    carla, dora = IPhone(hass, "Carla"), IPhone(hass, "Dora", "familie")
    await options(hass, washer, live=True, live_recipients=["notify.mobile_app_carla", "notify.familie"])
    await washer.run(60)
    await advance(hass, freezer, 600)
    carla.swipe()
    await advance(hass, freezer, 30)
    assert washer.cycle["live"]["gone"] == ["notify.mobile_app_carla"]
    before = len(carla.sent), len(dora.sent)
    await advance(hass, freezer, 600)
    assert len(carla.sent) == before[0] and len(dora.sent) > before[1]
    dora.swipe()
    await advance(hass, freezer, 30)
    assert set(washer.cycle["live"]["gone"]) == {"notify.mobile_app_carla", "notify.familie"}


async def test_live_test_can_be_swiped_away(hass: HomeAssistant, washer: Appliance) -> None:
    phone, steps = IPhone(hass, "Carla"), 0
    notifier = hass.data[DATA_MANAGER].notifier

    async def sleep(seconds: float) -> None:
        nonlocal steps
        steps += 1
        if steps == 3:
            phone.swipe()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.vzug_panel.notifier._sleep", sleep)
        await notifier.async_test_live(hass.data[DATA_MANAGER].tracker.machines[washer.id], DEVICE({"live": True, "live_recipients": ["notify.mobile_app_carla"]}))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert [call["message"] == "clear_notification" for call in phone.sent] == [False, False, False, True]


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
    assert done["message"] == "Test · Fertig" and done["data"]["progress"] == 100 and clear["message"] == "clear_notification"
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

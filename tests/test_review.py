"""Kleine Fehler aus dem Review von 0.13.0, je einer nachgestellt."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from pathlib import Path
import re
import time
from typing import Any

import httpx2
import orjson
import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

from custom_components.vzug_panel import api
from custom_components.vzug_panel.button import _start
from custom_components.vzug_panel.calls import _ADDRESS
from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.discovery import PONG, _Answers
from custom_components.vzug_panel.settings import DEVICE, ROUTINE
from custom_components.vzug_panel.sounds import SOUNDS
from custom_components.vzug_panel.tracker import ENERGY, FINISHED, WATER

from .common import Appliance, advance, record
from .test_notifier import finish, shown
from .test_options import command


async def ready(hass: HomeAssistant, device: Appliance) -> Appliance:
    await device.setup()
    await hass.async_block_till_done(wait_background_tasks=True)
    return device


# ----- Laufverfolgung und Abfrage -----


@pytest.mark.parametrize("away", [True, False])
async def test_crease_guard_of_a_switched_off_appliance_ends(hass: HomeAssistant, freezer, setup, away: bool) -> None:
    """Wäsche im Knitterschutz genommen und am Wandschalter ausgeschaltet: nach 12 Stunden gilt sie wie sonst als ausgeräumt."""
    device = Appliance(hass)
    await setup()
    await device.run(5)
    await advance(hass, freezer, 300)
    await device.set(program_end=None, status="Knitterschutz")
    if away:
        await device.set(program="unavailable")
    freezer.tick(11 * 3600)
    await advance(hass, freezer, 60)
    assert device.cycle["phase"] == "crease"
    freezer.tick(3600)
    await advance(hass, freezer, 60)
    assert device.cycle["phase"] == ("idle" if away else "crease")


async def test_nothing_is_read_from_an_absent_appliance(hass: HomeAssistant, setup) -> None:
    """Einstellungen und Software fragen erst wieder, wenn das Gerät zurück ist; ihr letzter Stand bleibt."""
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.api, device.options = "1.8.0", {"U": {"Ton": command("boolean", "Tastenton", "true")}}
    await ready(hass, device)
    await device.set(program="unavailable")
    options, updates = device.appliance.options, device.appliance.updates
    asked: list[str] = []
    device.appliance.client.command = lambda component, command, *_, **__: asked.append(command)
    await options.async_refresh()
    await updates.async_refresh()
    del device.appliance.client.command
    assert not asked and options.data and updates.data.installed == "1.2.3"
    device.options["U"]["Ton"]["value"] = "false"
    await device.standby()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("switch.tumbler_tastenton").state == "off"


async def test_switched_off_during_an_update(hass: HomeAssistant, freezer, setup) -> None:
    device = Appliance(hass)
    device.api = "1.8.0"
    await ready(hass, device)
    updates = device.appliance.updates
    device.update = {**device.update, "status": "downloading"}
    await updates.async_refresh()
    assert updates.update_interval == timedelta(seconds=10)
    # Ein Aussetzer während der Aktualisierung ist normal: weiter hinsehen, aber nicht ohne Ende
    device.reachable = False
    await updates.async_refresh()
    assert updates.update_interval == timedelta(seconds=10)
    freezer.tick(1801)
    await updates.async_refresh()
    assert updates.update_interval == timedelta(hours=6)
    device.reachable, device.update = True, {**device.update, "status": "idle"}
    await device.poll()
    await updates.async_refresh()
    assert updates.data.status["status"] == "idle"


async def test_a_change_while_reading_is_kept(hass: HomeAssistant, setup, monkeypatch) -> None:
    """Rund 20 Anfragen dauern: was inzwischen geschaltet wurde, darf der ältere gelesene Wert nicht zurückstellen."""
    device = Appliance(hass, "Tumbler", "AdoraDry")
    device.options = {"U": {"Kind": command("boolean", "Kindersicherung", "false"), "Ton": command("boolean", "Tastenton", "true")}}
    await ready(hass, device)
    client, reached, go = device.appliance.client, asyncio.Event(), asyncio.Event()
    real = client._option

    async def slow(key: str, name: str) -> Any:
        if name == "Ton":
            reached.set()
            await go.wait()
        return await real(key, name)

    monkeypatch.setattr(client, "_option", slow)
    task = hass.async_create_task(device.appliance.options.async_refresh())
    await reached.wait()
    changes = async_capture_events(hass, "state_changed")
    for service, name in (("turn_on", "kindersicherung"), ("turn_off", "tastenton")):
        await hass.services.async_call("switch", service, {"entity_id": f"switch.tumbler_{name}"}, blocking=True)
    device.options["U"]["Ton"]["value"] = "true"  # am Gerät zurückgestellt, bevor es gelesen wird
    go.set()
    await task
    await hass.async_block_till_done()
    assert [e.data["new_state"].state for e in changes if e.data["entity_id"] == "switch.tumbler_kindersicherung"] == ["on"]
    assert hass.states.get("switch.tumbler_tastenton").state == "on"


async def test_only_its_own_sensors_are_written(hass: HomeAssistant, setup, monkeypatch) -> None:
    washer = Appliance(hass)
    Appliance(hass, "Tumbler", "AdoraDry")
    await setup()
    written: list[str] = []
    for item in hass.data["entity_components"]["sensor"].entities:
        if item.platform.platform_name == "vzug_panel":
            monkeypatch.setattr(item, "async_write_ha_state", lambda name=item.entity_id: written.append(name))
    hass.data[DATA_MANAGER].tracker.async_evaluate(washer.id)
    assert written and all("waschmaschine" in name for name in written)
    written.clear()
    hass.data[DATA_MANAGER].async_changed()
    assert any("tumbler" in name for name in written)


async def test_preselected_start_does_not_swing_between_two_minutes(hass: HomeAssistant, freezer, setup) -> None:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    device = Appliance(hass, "Spüler", "AdoraDish V6000")
    device.kind, device.programs = "GS", {50: {"id": 50, "name": "Eco", "status": "idle"}}
    device.program, device.selected = "Eco", {"id": 50, "name": "Eco", "status": "timed", "starttime": {"act": 7200}}
    await ready(hass, device)
    entity = next(e.entity_id for e in er.async_get(hass).entities.values() if e.translation_key == "program_start")
    assert hass.states.get(entity).state == "2026-12-23T10:00:00+00:00"
    device.selected["starttime"]["act"] = 7199
    await device.poll()
    assert hass.states.get(entity).state == "2026-12-23T10:00:00+00:00"
    device.selected["starttime"]["act"] = 10800
    await device.poll()
    assert hass.states.get(entity).state == "2026-12-23T11:00:00+00:00"


@pytest.mark.parametrize("together", [True, False])
async def test_last_two_unloaded_together(hass: HomeAssistant, setup, together: bool) -> None:
    devices = Appliance(hass), Appliance(hass, "Tumbler", "AdoraDry")
    await setup()
    calls = [lambda d=d: hass.config_entries.async_unload(d.entry.entry_id) for d in devices]
    if together:
        assert all(await asyncio.gather(*(call() for call in calls)))
    else:
        assert all([await call() for call in calls])
    assert DATA_MANAGER not in hass.data
    for device in devices:
        assert await hass.config_entries.async_setup(device.entry.entry_id)
    assert len(hass.data[DATA_MANAGER].tracker.machines) == 2


async def test_open_panel_hears_only_of_changes(hass: HomeAssistant, setup, hass_ws_client, hass_admin_user) -> None:
    washer = Appliance(hass)
    await setup()
    client, manager = await hass_ws_client(hass), hass.data[DATA_MANAGER]
    await client.send_json_auto_id({"type": "vzug_panel/subscribe"})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["event"]["admin"]

    async def heard() -> list[dict[str, Any]]:
        """Alles, was vor der Antwort auf einen Ping ankommt."""
        await hass.async_block_till_done()
        await client.send_json_auto_id({"type": "ping"})
        found = []
        while (message := await client.receive_json())["type"] != "pong":
            found.append(message["event"])
        return found

    await washer.poll()
    await washer.poll()
    assert await heard() == []
    await washer.run(30)
    assert (await heard())[-1]["devices"][0]["phase"] == "running"
    # Wer das Recht verliert, bekommt die gekürzte Fassung auch ohne Änderung am Gerät
    hass_admin_user.groups = []
    hass_admin_user.invalidate_cache()
    manager.async_changed()
    (event,) = await heard()
    assert event["admin"] is False and "routines" not in event


# ----- Meldungen -----

PHONE = "notify.mobile_app_ben"
ROUTINE_PUSH = [{"type": "push", "targets": [PHONE]}]


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    await hass.config.async_update(time_zone="Europe/Zurich", language="de", country="CH")
    freezer.move_to("2026-12-23T08:00:00+00:00")
    MockConfigEntry(domain="mobile_app", data={"device_name": "Ben", "user_id": "ben"}).add_to_hass(hass)
    machine = Appliance(hass)
    machine.sent, machine.anna = record(hass, "notify", "mobile_app_ben"), record(hass, "notify", "mobile_app_anna")
    await setup()
    await machine.note("Programm 30°C beendet")
    await machine.standby()
    return machine


async def routine(hass: HomeAssistant, machine: Appliance, event: str, steps: list[dict[str, Any]], **values: Any) -> None:
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_routine(ROUTINE({"name": event, "device_id": machine.id, "event": event, "steps": steps, **values}), settings.rev)


async def later(hass: HomeAssistant, machine: Appliance) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"VZUG_PANEL_LATER_{machine.id}"}, context=Context(user_id="ben"))
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"push": True, "recipients": ["notify.mobile_app_anna"]},
        {"push": True, "recipients": [PHONE], "remind": True, "remind_minutes": 5},
    ],
)
async def test_later_in_a_message_of_a_routine(hass: HomeAssistant, washer: Appliance, freezer, values: dict[str, Any]) -> None:
    """Der Knopf hält sein Versprechen auf dem Telefon, das ihn gedrückt hat, auch wenn die allgemeine Meldung dort schweigt."""
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"remind_minutes": 15, **values}))
    # Eine zweite Routine entscheidet auch über das Erinnern, ihre Bedingung ist aber nie erfüllt
    await routine(hass, washer, "done", ROUTINE_PUSH)
    never = {"type": "remind", "targets": [PHONE], "minutes": 5, "times": 1, "unless": []}
    await routine(hass, washer, "done", [never], conditions=[{"type": "state", "entity_id": "input_boolean.nie", "state": "on"}])
    await finish(hass, washer, freezer)
    assert len(shown(washer)) == 1
    washer.anna.clear()
    await later(hass, washer)
    minutes = values.get("remind_minutes", 15)
    await advance(hass, freezer, minutes * 60 - 30)
    assert len(shown(washer)) == 1
    await advance(hass, freezer, 60)
    assert len(shown(washer)) == 2 and not washer.anna
    await advance(hass, freezer, 3600)
    assert len(shown(washer)) == 2
    await later(hass, washer)
    await washer.run(60)
    await advance(hass, freezer, 3600)
    assert len(shown(washer)) == 2


async def test_later_ends_with_unloading(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await routine(hass, washer, "done", ROUTINE_PUSH)
    await finish(hass, washer, freezer)
    await later(hass, washer)
    hass.data[DATA_MANAGER].tracker.async_acknowledge(washer.id)
    await advance(hass, freezer, 7200)
    assert len(shown(washer)) == 1


@pytest.mark.parametrize("greeting", [False, True])
async def test_next_run_clears_the_message_of_a_routine(hass: HomeAssistant, washer: Appliance, freezer, greeting: bool) -> None:
    """"Fertig" ist überholt. Schreibt eine Routine beim Start selbst, ersetzt ihre Meldung die alte und darf nicht mit verschwinden."""
    await routine(hass, washer, "done", ROUTINE_PUSH)
    if greeting:
        await routine(hass, washer, "start", ROUTINE_PUSH)
    await finish(hass, washer, freezer)
    washer.sent.clear()
    await washer.run(60)
    await advance(hass, freezer, 30)
    assert [call["message"] == "clear_notification" for call in washer.sent] == [not greeting]


async def test_next_run_of_a_paused_appliance_clears_too(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Pausiert schreibt keine Routine: die alte Meldung bliebe sonst stehen."""
    await routine(hass, washer, "done", ROUTINE_PUSH)
    await routine(hass, washer, "start", ROUTINE_PUSH)
    await finish(hass, washer, freezer)
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"paused": True}))
    washer.sent.clear()
    await washer.run(60)
    await advance(hass, freezer, 30)
    assert [call["message"] for call in washer.sent] == ["clear_notification"]


async def test_next_run_does_not_write_to_other_services(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Nur Telefone verstehen "clear_notification", ein Chat zeigte es als Text."""
    chat = record(hass, "notify", "chat")
    await routine(hass, washer, "done", [{"type": "push", "targets": ["notify.chat"]}])
    await finish(hass, washer, freezer)
    assert len(chat) == 1
    await washer.run(60)
    await advance(hass, freezer, 30)
    assert len(chat) == 1


async def told(hass: HomeAssistant, machine: Appliance, message: str) -> None:
    """Eine Routine schreibt gerade."""
    manager = hass.data[DATA_MANAGER]
    await manager.notifier.async_tell(manager.tracker.machines[machine.id], [PHONE], message)


async def test_clearing_never_overtakes_the_new_message(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Eine "bald fertig"-Routine meldet ein kurzes Programm gleich beim Start, auch wenn das Entfernen noch unterwegs ist."""
    await routine(hass, washer, "done", ROUTINE_PUSH)
    await finish(hass, washer, freezer)
    arrived, go = [], asyncio.Event()

    async def slow(call) -> None:
        if call.data["message"] == "clear_notification":
            await go.wait()
        arrived.append(call.data["message"])

    hass.services.async_register("notify", "mobile_app_ben", slow)
    hass.data[DATA_MANAGER].notifier._on_event("start", hass.data[DATA_MANAGER].tracker.machines[washer.id], washer.cycle)
    message = hass.async_create_task(told(hass, washer, "Bald fertig"))
    for _ in range(50):
        await asyncio.sleep(0)
    go.set()
    await message
    await hass.async_block_till_done(wait_background_tasks=True)
    assert arrived == ["clear_notification", "Bald fertig"]


@pytest.mark.parametrize(("wait", "count"), [(870, 2), (120, 3)])
async def test_later_and_the_reminder_of_a_routine(hass: HomeAssistant, washer: Appliance, freezer, wait: int, count: int) -> None:
    """Erinnert die Routine selbst kurz vorher, folgt nicht gleich noch eine; eine frühe Meldung ersetzt die gewünschte Erinnerung nicht."""
    await hass.data[DATA_MANAGER].settings.async_save_device(washer.id, DEVICE({"remind_minutes": 15}))
    await routine(hass, washer, "done", ROUTINE_PUSH)
    await finish(hass, washer, freezer)
    await later(hass, washer)
    await advance(hass, freezer, wait)
    await told(hass, washer, "Wartet noch")
    await advance(hass, freezer, 900)
    assert len(shown(washer)) == count


# ----- Programm senden -----


@pytest.fixture
async def dishwasher(hass: HomeAssistant) -> Appliance:
    device = Appliance(hass, "Spüler", "AdoraDish V6000")
    device.kind, device.programs = "GS", {50: {"id": 50, "name": "Eco", "status": "idle"}}
    device.program, device.selected = "Eco", {"id": 50, "name": "Eco", "status": "selected", "starttime": {"act": 0, "min": 0, "max": 86400, "step": 1800}}
    return await ready(hass, device)


async def press(hass: HomeAssistant, device: Appliance, key: str) -> None:
    entity = next(item for item in hass.data["entity_components"]["button"].entities if item.appliance is device.appliance and item.translation_key == key)
    await entity.async_press()


async def test_old_appliance_does_not_swallow_the_start(hass: HomeAssistant, dishwasher: Appliance) -> None:
    """Vor hh 1.5 nimmt "setProgram" nur Kennung und Dauer: Startbefehl und Aufschub gingen still verloren."""
    appliance = dishwasher.appliance
    appliance.client.hh = (1, 4, 0)
    with pytest.raises(HomeAssistantError) as error:
        await _start(appliance)
    assert error.value.translation_key == "start_not_supported"
    appliance.start_delay = 2.0
    with pytest.raises(HomeAssistantError) as error:
        await press(hass, dishwasher, "send_program")
    assert error.value.translation_key == "delay_not_supported" and appliance.start_delay == 2.0
    assert not dishwasher.writes
    appliance.start_delay = 0
    await press(hass, dishwasher, "send_program")
    assert dishwasher.writes == [("setProgram", '{"id":50}')]


@pytest.mark.parametrize(
    ("limits", "seconds"),
    [
        ({"max": 86400, "step": 1800}, 7200), ({"max": 3600}, 3600), ({"min": 10800, "max": 86400}, 10800),
        ({"max": 10**400}, 7200), ({"max": "x"}, 7200), ({"max": 86400, "step": "x"}, 7200), ({"max": 86400, "step": -5}, 7200), ({"max": 86400, "min": []}, 7200),
    ],
)
async def test_start_delay_with_unusable_limits(hass: HomeAssistant, dishwasher: Appliance, limits: dict[str, Any], seconds: int | None) -> None:
    dishwasher.selected["starttime"] = {"act": 0, **limits}
    dishwasher.appliance.start_delay = 2.0
    await press(hass, dishwasher, "send_program")
    assert json.loads(dishwasher.writes[0][1]).get("starttime") == seconds


@pytest.mark.parametrize("limits", [None, {"act": 0, "max": 0}])
async def test_program_without_a_start_delay(hass: HomeAssistant, dishwasher: Appliance, limits: dict[str, Any] | None) -> None:
    """Der gewählte Aufschub geht nicht wortlos verloren."""
    dishwasher.selected = {"id": 50, "name": "Eco", "status": "selected", **({"starttime": limits} if limits else {})}
    dishwasher.appliance.start_delay = 2.0
    with pytest.raises(HomeAssistantError) as error:
        await press(hass, dishwasher, "send_program")
    assert error.value.translation_key == "delay_not_supported" and not dishwasher.writes


def test_panel_knows_every_error_of_a_button() -> None:
    folder = Path(api.__file__).parent
    keys = set(re.findall(r'translation_key="(\w+)"\)', (folder / "button.py").read_text()))
    texts = (folder / "panel/strings.js").read_text()
    assert len(keys) >= 3 and [key for key in keys if texts.count(f"err_{key}:") != 2] == []


# ----- Töne -----


async def test_stopped_while_waking_a_player(hass: HomeAssistant, entry, monkeypatch) -> None:
    """Zum Lesen der Lautstärke eingeschaltet, dann abgebrochen: wieder ausschalten, aber keine laufende Musik anhalten."""
    await hass.config.async_update(internal_url="http://192.0.2.1:8123")
    for name, state in (("aus", "off"), ("musik", "playing")):
        hass.states.async_set(f"media_player.{name}", state, {"supported_features": 128 | 256, **({"volume_level": 0.2} if state == "playing" else {})})
    calls = {name: record(hass, "media_player", name) for name in ("turn_on", "turn_off", "volume_set", "volume_mute", "play_media", "media_stop")}
    waiting = asyncio.Event()

    async def sleep(_seconds: float) -> None:
        waiting.set()
        await asyncio.Event().wait()

    monkeypatch.setattr("custom_components.vzug_panel.sounds._sleep", sleep)
    step = {"type": "sound", "players": ["media_player.aus", "media_player.musik"], "sound": next(iter(SOUNDS)), "repeat": 1, "volume": 30}
    task = hass.async_create_task(hass.data[DATA_MANAGER].routines.speakers.async_play(step))
    await waiting.wait()
    task.cancel()
    await asyncio.wait([task])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert {name: len(found) for name, found in calls.items() if found} == {"turn_on": 1, "turn_off": 1}
    assert calls["turn_off"][0]["entity_id"] == ["media_player.aus"]


# ----- Unbrauchbare Antworten eines defekten oder fremden Geräts -----

HUGE = "9" * 40


class Endless(httpx2.AsyncByteStream):
    def __init__(self, pause: float) -> None:
        self.pause, self.sent = pause, 0

    async def __aiter__(self):
        while True:
            self.sent += 65536 if not self.pause else 1
            yield b" " * (65536 if not self.pause else 1)
            await asyncio.sleep(self.pause)


@pytest.mark.parametrize("pause", [0, 0.01])
async def test_answer_without_an_end(hass: HomeAssistant, monkeypatch, pause: float) -> None:
    """Zu gross oder tropfenweise: die Anfrage endet, statt den Speicher zu füllen oder das Gerät für immer zu belegen."""
    monkeypatch.setattr(api, "WHOLE_TIMEOUT", 0.5)
    device, stream = Appliance(hass, add=False), Endless(pause)
    device.answers["ai getDeviceStatus"] = httpx2.Response(200, stream=stream)
    client = api.Client(f"http://{device.host}")
    async with asyncio.timeout(5):
        with pytest.raises(api.ApiError):
            await client.command("ai", "getDeviceStatus", attempts=1)
        assert (await client.command("hh", "getZHMode"))["value"] == 2
    assert stream.sent < 4 * 1024 * 1024
    await client.aclose()


@pytest.mark.parametrize("charset", ["hex", "gibtesnicht", "utf-7", "utf-16"])
async def test_odd_charset(hass: HomeAssistant, charset: str) -> None:
    device = Appliance(hass, add=False)
    content = b'{"value": "+2D0-"}' if charset == "utf-7" else b'{"value": "a"}'
    device.answers["ai getDeviceStatus"] = httpx2.Response(200, content=content, headers={"Content-Type": f"application/json; charset={charset}"})
    client = api.Client(f"http://{device.host}")
    try:
        (await client.command("ai", "getDeviceStatus", attempts=1))["value"].encode()
    except api.ApiError:
        assert charset == "utf-16"
    await client.aclose()


@pytest.mark.parametrize("charset", ["punycode", '" punycode"', '"-punycode!"'])
def test_punycode_is_not_decoded(charset: str) -> None:
    """Python braucht dafür quadratisch viel Zeit und hält Home Assistant so lange an. Es nimmt den Namen auch ungenau geschrieben an."""
    response = httpx2.Response(200, headers={"Content-Type": f"application/json; charset={charset}"})
    assert api._text(response, b"a-b") == "a-b"


async def test_answer_before_the_login_is_limited(monkeypatch) -> None:
    """Den Inhalt der Aufforderung zur Anmeldung liest httpx2 selbst und ganz ein."""
    stream = Endless(0)

    def respond(request: httpx2.Request) -> httpx2.Response:
        if "Authorization" in request.headers:
            return httpx2.Response(200, text='{"value": 2}')
        return httpx2.Response(401, headers={"WWW-Authenticate": 'Digest realm="x", nonce="y", qop="auth"'}, stream=stream)

    client = api.Client("http://192.0.2.9", "ich", "geheim")
    client._client = httpx2.AsyncClient(auth=client._auth, transport=httpx2.MockTransport(respond), event_hooks=api.HOOKS)
    async with asyncio.timeout(5):
        with pytest.raises(api.ApiError):
            await client.command("hh", "getZHMode", attempts=1)
    assert stream.sent < 4 * 1024 * 1024
    stream = httpx2.ByteStream(b"<html>401</html>")
    assert (await client.command("hh", "getZHMode", attempts=1))["value"] == 2
    await client.aclose()


@pytest.mark.parametrize("what", ["version", "depth"])
async def test_nothing_unstorable_is_kept(hass: HomeAssistant, setup, hass_storage, what: str) -> None:
    device = Appliance(hass)
    if what == "version":
        device.answers["hh getAPIVersion"] = httpx2.Response(200, json={"value": f"1.8.{HUGE}"})
    else:
        device.answers["hh getEcoInfo"] = httpx2.Response(200, text=f'{{"energy": {{"total": 5.5, "x": {"[" * 400}{"]" * 400}}}}}')
    await ready(hass, device)
    assert await hass.config_entries.async_unload(device.entry.entry_id)
    (kept,) = hass_storage["vzug_panel.devices"]["data"].values()
    assert orjson.dumps(kept)


async def test_huge_counter_does_not_stop_the_saving(hass: HomeAssistant, setup, hass_storage) -> None:
    """Zahlen über 64 Bit lassen sich nicht speichern: kein Gerät überstand danach einen Neustart ohne Verbindung."""
    device = Appliance(hass)
    device.answers["hh getEcoInfo"] = httpx2.Response(200, text=f'{{"energy": {{"total": 5.5, "program": {HUGE}}}, "water": {{"total": -{HUGE}}}}}')
    await ready(hass, device)
    assert hass.states.get("sensor.waschmaschine_energy").state == "5.5"
    assert await hass.config_entries.async_unload(device.entry.entry_id)
    (kept,) = hass_storage["vzug_panel.devices"]["data"].values()
    assert orjson.dumps(kept) and kept["eco"]["energy"]["total"] == 5.5


@pytest.mark.parametrize("what", ["options", "programs"])
async def test_number_and_length_are_limited(hass: HomeAssistant, what: str) -> None:
    device = Appliance(hass, "N" * 5000, "AdoraDish V6000")
    device.kind, device.api = "GS", "1.8.0"
    if what == "options":
        device.options = {"U": {f"Ton{n}": command("boolean", "T" * 5000, "true") for n in range(600)}}
    else:
        device.programs = {n: {"id": n, "name": f"P{n}" + "x" * 5000, "status": "idle"} for n in range(600)}
    device.errors, device.status = ["F" * 5000] * 500, "S" * 5000
    await ready(hass, device)
    await device.run(program="B" * 5000)
    states = hass.states.async_all()
    assert len(states) < 300 and (what == "programs" or len(hass.states.async_all("switch")) == api.MOST)
    assert what == "options" or len(device.appliance.programs) == api.MOST
    assert max(len(state.name) for state in states) <= 400 and max(len(json.dumps(dict(state.attributes), default=str)) for state in states) < 64 * 1024
    assert "B" * 255 in {state.state for state in states}


async def test_long_firmware_is_shortened_everywhere(hass: HomeAssistant, setup) -> None:
    """Nur an einer Stelle gekürzt, unterschieden sich Geräteliste und Aktualisierung."""
    device = Appliance(hass)
    device.api = "1.7.0"
    device.answers["ai getFWVersion"] = httpx2.Response(200, json={"SW": "V" * 3000, "apiVersion": "1.7.0"})
    await setup()
    registry = dr.async_get(hass)
    assert registry.async_get(device.id).sw_version == device.appliance.version == "V" * 100
    await hass.async_block_till_done(wait_background_tasks=True)
    assert device.appliance.updates.data.installed == "V" * 100
    assert registry.async_get(device.id).sw_version == device.appliance.version == "V" * 100


async def test_only_the_newest_notes_are_read(hass: HomeAssistant, freezer, setup) -> None:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    device = Appliance(hass)
    stamps = [(dt_util.utcnow() - timedelta(minutes=30 * n)).strftime("%Y-%m-%dT%H:%M:%SZ") for n in range(300)]
    notes = [{"date": stamp, "message": f"Programm P{n} beendet"} for n, stamp in enumerate(stamps)]
    # Unbrauchbare Einträge verdrängen keine brauchbaren
    device.answers["ai getLastPUSHNotifications"] = httpx2.Response(200, json=[{"date": 1}, "x", *notes])
    await setup()
    programs = {entry["program"] for entry in hass.data[DATA_MANAGER].log.entries(device.id)}
    assert programs == {f"P{n}" for n in range(50)} and device.appliance.data.note == "Programm P0 beendet"


def test_blacking_out_takes_no_time() -> None:
    for text in ("a" * 100_000, "a/" * 50_000, "1.2.3.4" * 15_000, "aa:" * 30_000):
        began = time.perf_counter()
        _ADDRESS.sub("<address>", text)
        assert time.perf_counter() - began < 1, text[:8]


@pytest.mark.parametrize(("pattern", "text"), [(FINISHED, "Programm" + " " * 992), (ENERGY, "Energie:" + " " * 20_000), (WATER, "Wasser:" + " " * 20_000)])
def test_reading_a_note_takes_no_time(pattern: re.Pattern[str], text: str) -> None:
    """Lauter Leerzeichen: Rechenzeit statt Uhr, damit ein beschäftigter Rechner nicht stört."""
    began = time.thread_time()
    assert pattern.search(text) is None
    assert time.thread_time() - began < 0.1


def test_search_takes_a_limited_number() -> None:
    answers = _Answers()
    for number in range(5000):
        answers.datagram_received(PONG, (f"10.0.{number // 256}.{number % 256}", 2047))
    assert len(answers.hosts) == 50


@pytest.mark.parametrize("url", ["https://{}:8443", "http://{}:8080", "https://{}", "http://{}"])
async def test_new_address_keeps_scheme_and_port(hass: HomeAssistant, url: str) -> None:
    device = Appliance(hass, add=False)
    entry = MockConfigEntry(domain="vzug_panel", unique_id=device.mac, data={"base_url": url.format("192.0.2.251"), "username": "a", "password": "b"})
    entry.add_to_hass(hass)
    info = DhcpServiceInfo(ip="192.0.2.252", hostname="vzug", macaddress=device.mac.replace(":", ""))
    result = await hass.config_entries.flow.async_init("vzug_panel", context={"source": "dhcp"}, data=info)
    assert result["reason"] == "already_configured" and entry.data == {"base_url": url.format("192.0.2.252"), "username": "a", "password": "b"}

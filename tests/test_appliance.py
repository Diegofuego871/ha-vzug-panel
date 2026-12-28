"""Client, Abfrage und Einrichtung: Eigenheiten der Geräte, Rhythmus, Übernahme aus 0.2, Sensoren."""

from __future__ import annotations

from datetime import timedelta

import httpx2
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.json import json_bytes
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vzug_panel.api import ApiError, Client, NotSupported, clean
from custom_components.vzug_panel.const import DATA_MANAGER, DOMAIN, PANEL_URL_PATH
from custom_components.vzug_panel.coordinator import remaining
from custom_components.vzug_panel.settings import DEVICE, ROUTINE

from .common import Appliance, advance


# ----- Client -----


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (httpx2.Response(200, json={"error": {"code": 404}}), NotSupported),
        (httpx2.Response(404), NotSupported),
        (httpx2.Response(503), ApiError),
        (httpx2.Response(200, text="<html>"), ApiError),
        (httpx2.Response(200, json=[1]), ApiError),
        (httpx2.Response(302, headers={"Location": "http://192.0.2.254/"}), ApiError),
    ],
)
async def test_errors_never_name_the_address(hass: HomeAssistant, answer: httpx2.Response, error: type[Exception]) -> None:
    device = Appliance(hass, add=False)
    device.answers["ai getDeviceStatus"] = answer
    client = Client(f"http://{device.host}")
    with pytest.raises(error) as caught:
        await client.status()
    device.reachable = False
    with pytest.raises(ApiError) as gone:
        await client.status()
    assert device.host not in f"{caught.value}{gone.value}" and str(gone.value) == "getDeviceStatus: ConnectError"


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (httpx2.Response(200, text="[" * 200000 + "]" * 200000), "invalid JSON"),
        (httpx2.Response(401, headers={"WWW-Authenticate": "Digest foo"}), "ValueError"),
        (httpx2.Response(401, headers={"WWW-Authenticate": 'Digest realm="t", nonce="a", qop="auth-int"'}), "NotImplementedError"),
    ],
)
async def test_unreadable_answers_are_an_ordinary_error(hass: HomeAssistant, answer: httpx2.Response, error: str) -> None:
    device = Appliance(hass, add=False)
    device.answers["ai getDeviceStatus"] = answer
    with pytest.raises(ApiError) as caught:
        await Client(f"http://{device.host}", "name", "wort").status()
    assert str(caught.value) == f"getDeviceStatus: {error}"


async def test_cut_off_messages(hass: HomeAssistant) -> None:
    device = Appliance(hass, add=False)
    device.answers["ai getLastPUSHNotifications"] = httpx2.Response(200, text='[{"date":"2026-01-01T10:00:00Z","message":"A"}\n,{"date":"2025-05-21T10:24:55Z","message"]')
    assert [item["message"] for item in await Client(f"http://{device.host}").notifications()] == ["A"]


@pytest.mark.parametrize(
    ("sent", "name"),
    [("W\\ud800x", "W?x"), ("W\\uD800x", "W?x"), ("W\\udfff", "W?"), ("\\ud83d\\ud83d\\ude00", "?😀"), ("\\ud83d\\ude00", "😀"), ("😀", "😀"), ("W\\\\ud800", "W\\ud800")],
)
async def test_half_characters_can_be_stored(hass: HomeAssistant, sent: str, name: str) -> None:
    """Ein halbes Zeichenpaar im Namen hinderte Home Assistant daran, das ganze Geräteverzeichnis zu speichern. Ganze bleiben, wie sie sind."""
    device = Appliance(hass)
    device.answers["hh getDeviceInfo"] = httpx2.Response(200, text=f'{{"name":"{sent}","description":"M","type":"WA"}}')
    device.answers["ai getLastPUSHNotifications"] = httpx2.Response(200, text=f'[{{"date":"2026-01-01T10:00:00Z","message":"{sent}"}},{{"date":"2025')
    await device.setup()
    found = dr.async_get(hass).async_get(device.id).name, device.appliance.data.note
    assert found == (name, name) and json_bytes(found)


async def test_older_appliance_without_device_info(hass: HomeAssistant) -> None:
    device = Appliance(hass, "", "Adora SLQ")
    device.answers["hh getDeviceInfo"] = httpx2.Response(200, json={"error": {"code": 404}})
    device.answers["ai getModelDescription"] = httpx2.Response(200, text="Adora SLQ")
    await device.setup()
    assert dr.async_get(hass).async_get(device.id).name == "Adora SLQ"


def test_remaining() -> None:
    times = {"1h23": timedelta(minutes=83), "0h05": timedelta(minutes=5), "100h00": timedelta(hours=100), "0h00": None, "": None, "12:30": None, "99999999h00": None, f"{'9' * 5000}h00": None, "1h9999": None}
    assert {end: remaining({"ProgramEnd": {"End": end}}) for end in times} == times
    assert remaining({}) is None and remaining({"ProgramEnd": None}) is None


# ----- Abfrage -----


async def test_sleeping_appliance_is_left_alone(hass: HomeAssistant, freezer) -> None:
    device = Appliance(hass)
    await device.setup()
    await device.standby()
    await advance(hass, freezer, 15)  # die Einstellungen werden beim Einschlafen noch einmal gelesen
    device.calls.clear()
    await advance(hass, freezer, 180)
    assert set(device.calls) == {"ai getLastPUSHNotifications"}
    await advance(hass, freezer, 120)
    assert device.calls.count("ai getDeviceStatus") == 1
    # Eine neue Meldung: jetzt sofort ganz nachsehen
    device.calls.clear()
    for text in ("Erste", "Zweite"):
        device.notes.insert(0, {"date": dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "message": text})
        await advance(hass, freezer, 60)
    assert "ai getDeviceStatus" in device.calls


async def test_a_short_dropout_is_bridged(hass: HomeAssistant, freezer) -> None:
    device = Appliance(hass)
    await device.setup()
    machine = hass.data[DATA_MANAGER].tracker.machines[device.id]
    device.reachable = False
    await device.poll(2)
    assert machine.readings is not None
    await device.poll()
    assert machine.readings is None
    device.reachable = True
    await device.poll()
    assert machine.readings is not None


async def test_unknown_program_command_is_not_asked_again(hass: HomeAssistant, freezer) -> None:
    device = Appliance(hass)
    await device.setup()
    await device.run()
    await device.poll(3)
    # Einmal beim Zustand, einmal beim Lesen der wählbaren Programme
    assert device.calls.count("hh getProgram") == 2


async def test_end_does_not_jitter(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    device = Appliance(hass)
    await device.setup()
    await device.run(60)
    end = device.cycle["end"]
    freezer.tick(95)
    await device.poll()
    assert device.cycle["end"] == end
    await device.set(program_end=device.end + timedelta(minutes=5))
    assert device.cycle["end"] != end


async def test_zeros_do_not_reset_the_counter(hass: HomeAssistant) -> None:
    device = Appliance(hass)
    await device.setup()
    device.eco = {"water": {"total": 0}, "energy": {"total": 0}}
    await device.poll()
    assert hass.states.get("sensor.waschmaschine_energy").state == "96.3"


# ----- Einrichtung -----


async def test_sensors(hass: HomeAssistant, freezer) -> None:
    device = Appliance(hass)
    device.eco = {}
    await device.setup()
    assert hass.states.get("sensor.waschmaschine_status").state == "idle" and hass.states.get("sensor.waschmaschine_energy") is None
    device.eco = {"energy": {"total": 4.4}}
    await device.run(30)
    assert hass.states.get("sensor.waschmaschine_status").state == "running" and hass.states.get("sensor.waschmaschine_programme").state == "40°C Buntwäsche"
    assert hass.states.get("sensor.waschmaschine_energy").state == "4.4" and hass.states.get("sensor.waschmaschine_water") is None
    device.reachable = False
    await device.poll(3)
    assert hass.states.get("sensor.waschmaschine_status").state == "unavailable"


@pytest.mark.parametrize("total", ["1e999", "1" + "0" * 400, "Infinity", "NaN"])
async def test_impossible_counter(hass: HomeAssistant, total: str) -> None:
    device = Appliance(hass)
    device.answers["hh getEcoInfo"] = httpx2.Response(200, text=f'{{"energy":{{"total":{total},"program":0.4}},"water":{{"total":5}}}}')
    await device.setup()
    states = [hass.states.get(f"sensor.waschmaschine_{key}").state for key in ("energy", "energy_last_programme", "water")]
    assert states == ["unknown", "0.4", "5"]


async def test_panel_without_reachable_appliance(hass: HomeAssistant) -> None:
    device = Appliance(hass)
    device.reachable = False
    await hass.config_entries.async_setup(device.entry.entry_id)
    await hass.async_block_till_done()
    assert device.entry.state is ConfigEntryState.SETUP_RETRY and PANEL_URL_PATH in hass.data[DATA_PANELS]
    await hass.config_entries.async_remove(device.entry.entry_id)
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS] and DATA_MANAGER not in hass.data


async def test_two_appliances_share_one_panel(hass: HomeAssistant, setup, freezer) -> None:
    washer, dryer = Appliance(hass), Appliance(hass, "Tumbler", "AdoraDry V6000")
    await setup()
    manager = hass.data[DATA_MANAGER]
    assert len(manager.tracker.machines) == 2
    await hass.config_entries.async_remove(washer.entry.entry_id)
    await advance(hass, freezer, 5)
    assert hass.data[DATA_MANAGER] is manager and list(manager.tracker.machines) == [dryer.id]
    await hass.config_entries.async_remove(dryer.entry.entry_id)
    assert DATA_MANAGER not in hass.data


async def test_take_over_from_0_2(hass: HomeAssistant, hass_storage) -> None:
    """Einstellungen, Routinen, Name und Raum desselben Geräts bleiben; der alte Eintrag ohne Gerät verschwindet."""
    old_entry = MockConfigEntry(domain=DOMAIN, title="V-ZUG Panel")
    source = MockConfigEntry(domain="vzug", title="Adora")
    for item in (old_entry, source):
        item.add_to_hass(hass)
    washer = Appliance(hass, add=False)
    registry = dr.async_get(hass)
    old = registry.async_get_or_create(config_entry_id=source.entry_id, identifiers={("vzug", "1")}, connections={(dr.CONNECTION_NETWORK_MAC, washer.mac)}, name="Adora")
    area = ar.async_get(hass).async_create("Waschküche").id
    registry.async_update_device(old.id, name_by_user="Wäsche", area_id=area)
    assert await hass.config_entries.async_setup(old_entry.entry_id)
    settings = hass.data[DATA_MANAGER].settings
    await settings.async_save_device(old.id, DEVICE({"color": "#2563eb"}))
    await settings.async_save_device("andere", DEVICE({"others": True, "others_all": False, "others_devices": [old.id]}))
    await settings.async_save_routine(ROUTINE({"name": "x", "device_id": old.id, "event": "done", "steps": [{"type": "wait", "minutes": 5}]}), 0)

    entity = er.async_get(hass).async_get_or_create("switch", "vzug", "1", config_entry=source, device_id=old.id)
    before = registry.async_get(old.id), source.as_dict()
    washer.entry.add_to_hass(hass)
    await washer.setup()
    # Die andere Integration bleibt unberührt: es wird nur gelesen
    assert (registry.async_get(old.id), source.as_dict()) == before and er.async_get(hass).async_get(entity.entity_id) == entity
    device = registry.async_get(washer.id)
    assert washer.id != old.id and (device.name_by_user, device.area_id) == ("Wäsche", area)
    assert settings.device("andere")["others_devices"] == [washer.id] and settings.device(washer.id)["color"] == "#2563eb" and settings.routines[0]["device_id"] == washer.id
    assert hass.config_entries.async_entries(DOMAIN) == [washer.entry] and hass.data[DATA_MANAGER].settings is settings
    assert "vzug_panel.settings" in hass_storage and PANEL_URL_PATH in hass.data[DATA_PANELS]


@pytest.mark.parametrize("date", ["2026-00-00T00:00:00Z", "0001-01-01T00:00:00+02:00", "2026-12-23T09:00:00", "gestern"])
@pytest.mark.parametrize("place", [0, 1])
async def test_message_with_an_impossible_date(hass: HomeAssistant, setup, freezer, date: str, place: int) -> None:
    """Etwa nach einem Stromausfall ohne Uhrzeit: diese Meldung zählt nicht, das Gerät bleibt verfügbar."""
    freezer.move_to("2026-12-23T08:00:00+00:00")
    machine = Appliance(hass)
    machine.notes = [{"date": "2026-12-23T07:00:00Z", "message": "Programm Eins beendet"}, {"date": "2026-12-22T07:00:00Z", "message": "Programm Zwei beendet"}]
    machine.notes.insert(place, {"date": date, "message": "Programm Falsch beendet"})
    await setup()
    assert machine.appliance.last_update_success and machine.cycle["last_program"] == "Eins"
    assert [text for _, text in machine.appliance.data.notes] == ["Programm Eins beendet", "Programm Zwei beendet"]


@pytest.mark.parametrize("starting", [True, False])
async def test_switched_off_does_not_hold_up_the_start(hass: HomeAssistant, starting: bool) -> None:
    """Beim Start wartet Home Assistant auf jedes Gerät: ein ausgeschaltetes wird nur einmal und nur kurz gefragt, danach übernimmt der nächste Versuch."""
    device, waits = Appliance(hass), []
    real = device.respond

    def silent(request: httpx2.Request) -> httpx2.Response:
        waits.append(request.extensions["timeout"]["connect"])
        raise httpx2.ConnectTimeout("no answer", request=request)

    device.respond = silent
    if starting:
        hass.set_state(CoreState.not_running)
    await hass.config_entries.async_setup(device.entry.entry_id)
    assert device.entry.state is ConfigEntryState.SETUP_RETRY and waits == [3 if starting else 10]

    def answer(request: httpx2.Request) -> httpx2.Response:
        waits.append(request.extensions["timeout"]["connect"])
        return real(request)

    device.respond = answer
    waits.clear()
    if starting:
        hass.set_state(CoreState.running)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    else:
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert device.entry.state is ConfigEntryState.LOADED and set(waits) == {10}


async def test_short_wait_only_for_the_first_contact(hass: HomeAssistant) -> None:
    device, waits = Appliance(hass), []
    real = device.respond

    def answer(request: httpx2.Request) -> httpx2.Response:
        waits.append(request.extensions["timeout"]["connect"])
        return real(request)

    device.respond = answer
    hass.set_state(CoreState.not_running)
    await device.setup()
    assert device.entry.state is ConfigEntryState.LOADED and waits[0] == 3 and set(waits[1:]) == {10}


@pytest.mark.parametrize(("mode", "state"), [("0", "off"), ("1", "display"), ("2", "operate"), ("false", "off"), ("true", "display"), ("1.0", "unknown"), ("3", "unknown"), ('"1"', "unknown")])
async def test_mode_of_vzug_home(hass: HomeAssistant, mode: str, state: str) -> None:
    device = Appliance(hass)
    device.answers["hh getZHMode"] = httpx2.Response(200, text=f'{{"value":{mode}}}')
    await device.setup()
    found = hass.states.get("sensor.waschmaschine_v_zug_home")
    assert found and found.state == state


# ----- Ein Zähler auf 0, geschlossene Verbindung -----


async def test_one_counter_drops_to_zero(hass: HomeAssistant, setup) -> None:
    """Das Energie-Dashboard hielte die Rückkehr des alten Stands für neuen Verbrauch."""
    washer = Appliance(hass)
    await setup()
    energy, water = washer.eco["energy"], washer.eco["water"]
    for missing in ({"total": 0, "program": 0}, {"total": 0.0}, None):
        washer.eco = {"water": {"total": 6901.0, "program": 7.2}, **({"energy": missing} if missing is not None else {})}
        await washer.poll()
        assert washer.appliance.data.eco == {"water": washer.eco["water"], "energy": energy}
    washer.eco = {"water": {"total": 0}, "energy": {"total": 97.0, "program": 0.7}}
    await washer.poll()
    assert washer.appliance.data.eco == {"water": {"total": 6901.0, "program": 7.2}, "energy": washer.eco["energy"]} and water["total"] == 6893.8


async def test_counters_cleared_on_purpose(hass: HomeAssistant, setup) -> None:
    """Nach "Löschen" gilt die 0, auch wenn ein Zähler früher weiterzählt als der andere."""
    washer = Appliance(hass)
    await setup()
    washer.appliance.cleared = True
    for eco in ({"water": {"total": 0}, "energy": {"total": 0.2}}, {"water": {"total": 0}, "energy": {"total": 0.4}}):
        washer.eco = eco
        await washer.poll()
        assert washer.appliance.data.eco == eco


async def test_closed_connection_is_an_ordinary_error(hass: HomeAssistant) -> None:
    device = Appliance(hass, add=False)
    client = Client(f"http://{device.host}")
    await client.status()
    await client.aclose()
    with pytest.raises(ApiError) as caught:
        await client.status()
    assert str(caught.value) == "getDeviceStatus: closed"


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("Programmende (Türsieb reinigen)\nEcoManagement \ue301 0,8 kWh", "Programmende (Türsieb reinigen)\nEcoManagement 0,8 kWh"),
        ("40°C · ½ Ladung 👨‍👩‍👧", "40°C · ½ Ladung 👨‍👩‍👧"),
        ("Eins\r\n\r\n \ue301 \nZwei\x07drei vier\uffff", "Eins\nZwei drei vier"),
        ("\ue301", None),
    ],
)
async def test_symbols_only_the_appliance_can_show(hass: HomeAssistant, setup, raw: str, shown: str | None) -> None:
    """Die Geräte haben eine eigene Symbolschrift. Anderswo erschiene dafür ein Viereck, in Kacheln wie in Meldungen."""
    washer = Appliance(hass)
    await setup()
    await washer.set(program=raw if "\n" not in raw and shown else "Baumwolle", status=raw, last_notification=(raw, dt_util.utcnow()))
    readings = washer.appliance.data
    assert readings.status == shown and (readings.note or None) == shown and (readings.notes[0][1] or None) == shown
    assert "\ue301" not in readings.program


async def test_program_name_without_symbols(hass: HomeAssistant, setup) -> None:
    washer = Appliance(hass)
    await setup()
    await washer.run(60, program="\ue301 Baumwolle  \ue30240°C")
    assert washer.cycle["program"] == "Baumwolle 40°C"
    assert clean("halbes\ud83dZeichen") == "halbes Zeichen"


async def test_crease_guard_known_despite_a_symbol(hass: HomeAssistant, setup) -> None:
    washer = Appliance(hass)
    await setup()
    await washer.run(60)
    await washer.set(program_end=None, program="active", status="Knitterschutz\n\ue301 0,8 kWh")
    assert washer.cycle["phase"] == "crease"

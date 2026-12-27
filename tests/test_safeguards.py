"""Fremdes Gerät unter der gespeicherten Adresse, falsche Uhr am Gerät, zwei Fenster mit denselben Einstellungen."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import httpx2
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.util import dt as dt_util

from custom_components.vzug_panel.const import DATA_MANAGER, DOMAIN
from custom_components.vzug_panel.settings import DEVICE

from .common import NETWORK, Appliance, advance, record
from .test_notifier import shown
from .test_websocket import ask

PROGRAM = "Programm 40°C Buntwäsche beendet – Energie: 0,4kWh, Wasser: 102ℓ"

# ----- Fremdes Gerät -----


def swap(one: Appliance, other: Appliance) -> None:
    NETWORK[one.host], NETWORK[other.host] = other, one


@pytest.fixture
async def pair(hass: HomeAssistant, freezer, setup) -> tuple[Appliance, Appliance]:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    washer, dryer = Appliance(hass), Appliance(hass, "Tumbler", "AdoraDry V6000")
    for device in (washer, dryer):
        # Jedes Gerät nennt im Status seine eigene Nummer
        real = device.respond

        def respond(request: httpx2.Request, device: Appliance = device, real: Any = real) -> httpx2.Response:
            answer = real(request)
            if request.url.params["command"] == "getDeviceStatus" and request.url.path == "/ai":
                return httpx2.Response(200, json={**answer.json(), "Serial": f"nr-{device.name}"})
            return answer

        device.respond = respond
    await setup()
    return washer, dryer


async def test_other_appliance_while_running(hass: HomeAssistant, pair, caplog) -> None:
    """Zwei Geräte tauschen ihre Adresse, ohne dass eine Abfrage ausfällt: nichts Fremdes übernehmen, nichts dorthin schicken."""
    washer, dryer = pair
    await dryer.run(60, "Schranktrocken")
    swap(washer, dryer)
    await washer.poll()
    assert washer.cycle["phase"] == "idle" and hass.states.get("binary_sensor.waschmaschine_connection").state == "off"
    assert hass.states.get("sensor.waschmaschine_programme").state == "unavailable"
    await washer.poll(4)
    assert washer.cycle["phase"] == "idle" and not washer.appliance.last_update_success
    # Home Assistant schaltet die Zeilen von httpx2 ab
    text = "\n".join(record.getMessage() for record in caplog.records if record.name != "httpx2")
    assert "another appliance answers" in text and not any(secret in text for secret in ("nr-", dryer.mac, washer.mac, dryer.host))
    NETWORK[washer.host], NETWORK[dryer.host] = washer, dryer
    await washer.poll()
    assert washer.appliance.last_update_success and hass.states.get("binary_sensor.waschmaschine_connection").state == "on"


async def test_other_appliance_without_a_number(hass: HomeAssistant, pair) -> None:
    washer, dryer = pair
    real = dryer.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        answer = real(request)
        if request.url.params["command"] != "getDeviceStatus" or request.url.path != "/ai":
            return answer
        return httpx2.Response(200, json={key: value for key, value in answer.json().items() if key != "Serial"})

    dryer.respond = respond
    await dryer.run(60, "Schranktrocken")
    swap(washer, dryer)
    await washer.poll()
    assert washer.cycle["phase"] == "idle" and not washer.appliance.last_update_success


async def test_other_appliance_while_ours_has_no_number(hass: HomeAssistant, pair) -> None:
    washer, dryer = pair
    real = washer.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        answer = real(request)
        if request.url.params["command"] != "getDeviceStatus" or request.url.path != "/ai":
            return answer
        return httpx2.Response(200, json={key: value for key, value in answer.json().items() if key != "Serial"})

    washer.respond = respond
    await hass.config_entries.async_reload(washer.entry.entry_id)
    await hass.async_block_till_done()
    await dryer.run(60, "Schranktrocken")
    swap(washer, dryer)
    await washer.poll()
    assert washer.cycle["phase"] == "idle" and not washer.appliance.last_update_success


async def test_foreign_messages_while_asleep(hass: HomeAssistant, pair, freezer) -> None:
    """Ohne eine einzige eigene Meldung fiel die erste fremde nicht als neu auf."""
    washer, dryer = pair
    dryer.notes = [{"date": f"2026-12-{day}T07:00:00Z", "message": PROGRAM} for day in (23, 22)]
    await washer.poll()
    swap(washer, dryer)
    freezer.tick(60)
    await washer.appliance.async_refresh()
    await hass.async_block_till_done()
    assert not entries(hass, washer) and not washer.appliance.last_update_success


async def test_other_appliance_after_an_outage(hass: HomeAssistant, pair) -> None:
    washer, dryer = pair
    await washer.set(program="unavailable")
    swap(washer, dryer)
    await washer.poll(2)
    assert not washer.appliance.last_update_success and washer.cycle["phase"] == "idle"


async def test_other_appliance_at_the_start(hass: HomeAssistant, pair) -> None:
    """Früher entstand unter jedem Eintrag ein zweites, falsches Gerät."""
    washer, dryer = pair
    for device in pair:
        assert await hass.config_entries.async_unload(device.entry.entry_id)
    swap(washer, dryer)
    for device in pair:
        await hass.config_entries.async_setup(device.entry.entry_id)
    await hass.async_block_till_done()
    registry = dr.async_get(hass)
    for device in pair:
        assert device.entry.state is ConfigEntryState.LOADED and not device.appliance.last_update_success
        (found,) = dr.async_entries_for_config_entry(registry, device.entry.entry_id)
        assert found.identifiers == {(DOMAIN, device.mac)}


async def test_new_number_of_the_same_appliance(hass: HomeAssistant, pair) -> None:
    """Meldet dasselbe Gerät eine andere Nummer, etwa nach einer Reparatur, läuft es ohne Aussetzer weiter."""
    washer, _ = pair
    real = washer.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        answer = real(request)
        return httpx2.Response(200, json={**answer.json(), "Serial": "neu"}) if request.url.params["command"] == "getDeviceStatus" and request.url.path == "/ai" else answer

    washer.respond = respond
    await washer.poll(2)
    assert washer.appliance.last_update_success


async def test_other_spelling_of_the_same_address(hass: HomeAssistant, pair) -> None:
    """Eine neue Software kann die MAC anders schreiben: es bleibt dasselbe Gerät."""
    washer, _ = pair
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    washer.answers["ai getMacAddress"] = httpx2.Response(200, text=washer.mac.upper().replace(":", "_"))
    assert await hass.config_entries.async_setup(washer.entry.entry_id)
    await hass.async_block_till_done()
    assert washer.appliance.last_update_success
    assert len(dr.async_entries_for_config_entry(dr.async_get(hass), washer.entry.entry_id)) == 1


@pytest.mark.parametrize(("answers", "taken"), [("same", True), ("other", False), ("nothing", True), ("locked", True)])
async def test_address_from_the_network(hass: HomeAssistant, answers: str, taken: bool) -> None:
    """Antwortet dort sicher ein anderes Gerät, bleibt die alte Adresse. Die Anmeldung geht beim Nachsehen nicht mit."""
    device = Appliance(hass, add=False)
    other = Appliance(hass, "Anderes", add=False)
    seen: list[str | None] = []
    entry = device.entry
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={"base_url": "http://192.0.2.253", "username": "a", "password": "b"})
    target = {"same": device, "other": other, "nothing": device, "locked": device}[answers]
    if answers == "nothing":
        target.reachable = False
    if answers == "locked":
        target.password = "wort"
    real = target.respond

    def respond(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.headers.get("Authorization"))
        return real(request)

    target.respond = respond
    info = DhcpServiceInfo(ip=target.host, hostname="vzug", macaddress=device.mac.replace(":", ""))
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    assert result["reason"] == ("already_configured" if taken else "wrong_device")
    assert entry.data["base_url"] == (f"http://{target.host}" if taken else "http://192.0.2.253") and entry.data["username"] == "a"
    assert not any(seen)


# ----- Falsche Uhr -----


@pytest.fixture
async def washer(hass: HomeAssistant, freezer, setup) -> Appliance:
    freezer.move_to("2026-12-23T08:00:00+00:00")
    await hass.config.async_update(time_zone="UTC", language="de")
    machine = Appliance(hass)
    machine.sent = record(hass, "notify", "ben")
    await setup()
    await hass.data[DATA_MANAGER].settings.async_save_device(machine.id, DEVICE({"push": True, "recipients": ["notify.ben"]}))
    return machine


def entries(hass: HomeAssistant, machine: Appliance) -> list[dict[str, Any]]:
    return hass.data[DATA_MANAGER].log.entries(machine.id)


@pytest.mark.parametrize("known", [True, False])
@pytest.mark.parametrize("crease", [False, True])
@pytest.mark.parametrize("off", [-24 * 365 * 5, -26, -2, 2, 26])
async def test_wrong_clock(hass: HomeAssistant, washer: Appliance, freezer, off: int, crease: bool, known: bool) -> None:
    """Der Lauf wurde beobachtet: es gilt die eigene Uhr, nicht die des Geräts."""
    shift = timedelta(hours=off)
    if known:
        await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow() + shift - timedelta(hours=5)))
    before = len(entries(hass, washer))
    await advance(hass, freezer, 60)
    await washer.run(180)
    await advance(hass, freezer, 180 * 60)
    if crease:
        await washer.set(program="active", program_end=None, status="Auflockern")
        await advance(hass, freezer, 60)
    await washer.set(last_notification=(PROGRAM, dt_util.utcnow() + shift))
    await washer.standby()
    await advance(hass, freezer, 300)
    assert len(shown(washer)) == 1
    found = entries(hass, washer)
    assert len(found) == before + 1
    (last,) = [item for item in found if item["start"]]
    assert (dt_util.parse_datetime(last["finished"]) - dt_util.parse_datetime(last["start"])).total_seconds() == pytest.approx(180 * 60, abs=180)
    assert last["energy"] == "0.4" and washer.cycle["last_program"] == "40°C Buntwäsche"
    assert abs(dt_util.parse_datetime(washer.cycle["last_finished"]) - dt_util.utcnow()) < timedelta(minutes=10)
    # Nach einem Neustart meldet dieselbe Meldung nichts nochmals
    assert await hass.config_entries.async_unload(washer.entry.entry_id)
    assert await hass.config_entries.async_setup(washer.entry.entry_id)
    await advance(hass, freezer, 300)
    assert len(shown(washer)) == 1 and len(entries(hass, washer)) == before + 1


async def test_clock_set_back(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Nach einem Stromausfall beginnt manche Uhr wieder in der Vergangenheit: die neue Meldung ist dann älter als die letzte."""
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow()))
    await advance(hass, freezer, 7200)
    for _ in range(2):
        await washer.run(30)
        await advance(hass, freezer, 1800)
        await washer.set(last_notification=(PROGRAM, dt_util.utcnow() - timedelta(days=1000)))
        await washer.standby()
        await advance(hass, freezer, 120)
    assert len([message for message in shown(washer) if "Buntwäsche" in message]) == 2


async def test_clock_put_right(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Die Uhr ging vor und stimmt nun wieder: die nächste Meldung trägt eine frühere Zeit als die letzte und zählt trotzdem."""
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow() + timedelta(hours=9)))
    before = len(entries(hass, washer))
    await washer.run(30)
    await advance(hass, freezer, 1800)
    await washer.set(last_notification=(PROGRAM, dt_util.utcnow()))
    assert len(shown(washer)) == 1 and entries(hass, washer)[before - 1]["energy"] == "0.4"
    await washer.standby()
    # Fehlt eine Meldung einmal in der Antwort und kommt wieder, ist sie nicht neu
    kept = washer.notes[:]
    for notes in ([], kept[1:], kept):
        washer.notes = notes[:]
        await washer.poll()
    await advance(hass, freezer, 300)
    assert len(shown(washer)) == 1 and len(entries(hass, washer)) == before + 1


async def test_a_late_message_is_no_wrong_clock(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    """Das Gerät war beim Ende erreichbar, meldet es aber erst Stunden später: die Zeit des Geräts stimmt."""
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow()))
    await washer.run(30)
    await advance(hass, freezer, 1800)
    ended = dt_util.utcnow()
    await washer.set(program="active", program_end=None)
    await advance(hass, freezer, 3 * 3600)
    await washer.set(last_notification=(PROGRAM, ended))
    assert entries(hass, washer)[-1]["finished"] == ended.isoformat() and not shown(washer)


async def test_late_message_of_the_run_before(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow() - timedelta(hours=9)))
    await washer.run(180)
    await advance(hass, freezer, 300)
    await washer.set(last_notification=(PROGRAM, dt_util.utcnow() - timedelta(hours=2)))
    assert not shown(washer)


@pytest.mark.parametrize("early", [0, 40])
async def test_message_long_after_the_return(hass: HomeAssistant, washer: Appliance, freezer, early: int) -> None:
    """Nach dem Ausfall gilt der Lauf schon als beendet, erst dann liefert das Gerät die alte Meldung: seine Uhr stimmt."""
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow()))
    before = len(entries(hass, washer))
    await washer.run(60)
    await advance(hass, freezer, 60)
    await washer.set(program="unavailable")
    await advance(hass, freezer, (59 - early) * 60)
    ended = dt_util.utcnow()
    await advance(hass, freezer, 4 * 3600)
    washer.end = None
    await washer.set(program="standby")
    await advance(hass, freezer, 180)
    await washer.set(last_notification=(PROGRAM, ended))
    found = entries(hass, washer)
    assert len(found) == before + 1 and washer.cycle["last_finished"] == ended.isoformat() and not shown(washer)
    assert [item["energy"] for item in found if item["start"]] == ["0.4"]


@pytest.mark.parametrize("off", [-26, 0, 26])
@pytest.mark.parametrize("how", ["standby", "crease", "active"])
async def test_wrong_clock_and_an_early_end(hass: HomeAssistant, washer: Appliance, freezer, off: int, how: str) -> None:
    """Oft ist ein Programm lange vor der angesagten Zeit fertig. Zeigt das Gerät keine Restzeit mehr, gehört die Meldung zu diesem Lauf."""
    shift = timedelta(hours=off)
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow() + shift - timedelta(hours=5)))
    before = len(entries(hass, washer))
    await washer.run(180)
    await advance(hass, freezer, 150 * 60)
    washer.notes.insert(0, {"date": (dt_util.utcnow() + shift).strftime("%Y-%m-%dT%H:%M:%SZ"), "message": PROGRAM})
    washer.end = None
    ended = dt_util.utcnow()
    await washer.set(program="standby" if how == "standby" else "active", status="Auflockern" if how == "crease" else None)
    await advance(hass, freezer, 300)
    found = entries(hass, washer)
    (last,) = [item for item in found if item["start"]]
    assert len(shown(washer)) == 1 and len(found) == before + 1 and last["energy"] == "0.4"
    assert abs(dt_util.parse_datetime(last["finished"]) - ended) < timedelta(minutes=5)


@pytest.mark.parametrize("off", [-26, 0, 26])
@pytest.mark.parametrize("after", [50, 65])
async def test_end_of_crease_protection_with_a_wrong_clock(hass: HomeAssistant, washer: Appliance, freezer, off: int, after: int) -> None:
    shift, seen = timedelta(hours=off), []
    hass.data[DATA_MANAGER].tracker.async_listen(lambda event, _machine, _cycle: seen.append(event))
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow() + shift - timedelta(hours=5)))
    await washer.run(60)
    await advance(hass, freezer, 3600)
    washer.end = None
    await washer.set(program="active", status="Auflockern", last_notification=(PROGRAM, dt_util.utcnow() + shift))
    await advance(hass, freezer, after * 60)
    await washer.set(last_notification=("Knitterschutz endet in 5 Minuten", dt_util.utcnow() + shift))
    assert seen.count("crease") == 1


async def test_end_while_away_keeps_the_time_of_the_appliance(hass: HomeAssistant, washer: Appliance, freezer) -> None:
    await washer.set(last_notification=("Programm 30°C beendet", dt_util.utcnow()))
    await washer.run(120)
    await advance(hass, freezer, 60)
    await washer.set(program="unavailable")
    await advance(hass, freezer, 3600)
    ended = dt_util.utcnow()  # früher als angesagt
    await advance(hass, freezer, 2 * 3600)
    washer.program, washer.end = "standby", None
    await washer.set(last_notification=(PROGRAM, ended))
    assert entries(hass, washer)[-1]["finished"] == ended.isoformat() and not shown(washer)


# ----- Zwei Fenster -----


async def test_two_windows_with_the_same_settings(hass: HomeAssistant, washer: Appliance, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    settings = hass.data[DATA_MANAGER].settings
    base = settings.device(washer.id)
    one, two = {**base, "color": "#2563eb"}, {**base, "name": "Unten"}
    assert (await ask(client, "save_device", device_id=washer.id, options=one, base=base))["success"]
    assert (await ask(client, "save_device", device_id=washer.id, options=two, base=base))["error"]["code"] == "conflict"
    assert settings.device(washer.id) == DEVICE(one)
    # Bewusst überschrieben, und ein altes offenes Panel ohne diese Angabe speichert weiter wie bisher
    assert (await ask(client, "save_device", device_id=washer.id, options=two, base=one))["success"]
    assert (await ask(client, "save_device", device_id=washer.id, options=one))["success"]


# ----- Fremder Rechner gibt sich als Gerät aus -----


@pytest.mark.parametrize("loaded", [True, False])
@pytest.mark.parametrize(("old", "taken"), [("answers", False), ("gone", True), ("other", True), ("locked", True)])
async def test_new_address_only_if_the_old_one_is_silent(hass: HomeAssistant, freezer, setup, old: str, taken: bool, loaded: bool) -> None:
    """Die MAC nennt der fremde Rechner selbst. Solange das echte Gerät antwortet, bleibt es dabei."""
    device, fake = Appliance(hass), Appliance(hass, "Falsch", add=False)
    if loaded:
        await setup()
    fake.mac = device.mac
    if old == "gone":
        device.reachable = False
    elif old == "other":
        NETWORK[device.host] = Appliance(hass, "Anderes", add=False)
    elif old == "locked":
        device.password = "wort"
    info = DhcpServiceInfo(ip=fake.host, hostname="vzug", macaddress=device.mac.replace(":", ""))
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    await hass.async_block_till_done()
    assert result["reason"] == "already_configured"
    assert device.entry.data["base_url"] == f"http://{fake.host if taken else device.host}"
    if not taken:
        assert not fake.calls

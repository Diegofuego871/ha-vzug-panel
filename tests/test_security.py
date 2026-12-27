"""
Zusagen zur Anmeldung, vollständig statt am Beispiel (Vorbild: Alarmageddon).

- Jeder WebSocket-Befehl verlangt einen Administrator, ausser den zwei lesenden in READING; ein neuer Befehl ohne Eintrag in COMMANDS lässt die Tests scheitern.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, nie Daten des Nutzers.
- Was HACS bei der Aufnahme von Alarmageddon, Device Panel und UniFi Dynamic beanstandet hat, kommt hier nie vor: Dateien ohne Anmeldung,
  Dateizugriffe im Event-Loop, Zugriff auf Interna anderer Integrationen, Eingriffe in deren Geräte und Entitäten.
- Zugangsdaten der V-ZUG-Geräte stehen nur im Konfigurationseintrag von Home Assistant, nie im Panel, in Zuständen oder im Log.
"""

from __future__ import annotations

import builtins
import json
import logging
import os
from pathlib import Path
import re
import sys
import threading

import pytest
from homeassistant.components.websocket_api import DOMAIN as WS_DOMAIN
from homeassistant.core import HomeAssistant

from custom_components.vzug_panel.calls import _ADDRESS
from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.settings import ROUTINE as ROUTINE_SCHEMA

from .common import Appliance, record

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel"

# Jeder Befehl mit einer gültigen kleinsten Nachricht
ROUTINE = {"name": "x", "device_id": "x", "event": "done", "steps": [{"type": "wait", "minutes": 1}]}
COMMANDS: dict[str, dict] = {
    "vzug_panel/subscribe": {},
    "vzug_panel/choices": {},
    "vzug_panel/save_device": {"device_id": "x", "options": {}},
    "vzug_panel/save_order": {"device_ids": ["x"]},
    "vzug_panel/save_areas": {"area_ids": ["x"]},
    "vzug_panel/save_routine": {"rev": 0, "routine": ROUTINE},
    "vzug_panel/delete_routine": {"rev": 0, "routine_id": "x"},
    "vzug_panel/test_routine": {"routine": ROUTINE},
    "vzug_panel/test_step": {"device_id": "x", "step": ROUTINE["steps"][0]},
    "vzug_panel/test_push": {"device_id": "x", "options": {}},
    "vzug_panel/test_live": {"device_id": "x", "options": {}},
    "vzug_panel/log": {"device_id": "x"},
    "vzug_panel/acknowledge": {"device_id": "x"},
}

# Entscheid des Nutzers (2026-12-23): Kacheln und Protokoll darf jeder Benutzer sehen, rein lesend
READING = {"vzug_panel/subscribe", "vzug_panel/log"}


def test_every_command_is_listed(hass: HomeAssistant, entry) -> None:
    assert {name for name in hass.data[WS_DOMAIN] if name.startswith("vzug_panel/")} == set(COMMANDS)


@pytest.mark.parametrize("command", sorted(set(COMMANDS) - READING))
async def test_commands_need_an_admin(hass: HomeAssistant, entry, hass_ws_client, hass_read_only_access_token: str, command: str) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": command, **COMMANDS[command]})
    answer = await client.receive_json()
    assert answer["success"] is False and answer["error"]["code"] == "unauthorized"


async def test_other_users_only_read_what_the_tile_shows(hass: HomeAssistant, setup, hass_ws_client, hass_read_only_access_token: str) -> None:
    washer = Appliance(hass)
    await washer.setup()
    manager = hass.data[DATA_MANAGER]
    await manager.settings.async_save_device(washer.id, {**manager.settings.device(washer.id), "recipients": ["notify.mobile_app_anna"], "color": "#2563eb"})
    await manager.settings.async_save_routine(ROUTINE_SCHEMA({**ROUTINE, "name": "Geheime Routine", "device_id": washer.id}), 0)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "vzug_panel/subscribe"})
    assert (await client.receive_json())["success"]
    first = (await client.receive_json())["event"]
    # Auch jede spätere Nachricht ist gekürzt
    await washer.run(60)
    later = (await client.receive_json())["event"]
    for data in (first, later):
        assert set(data) == {"devices", "version", "admin"} and data["admin"] is False
        (tile,) = data["devices"]
        assert set(tile) == {"id", "area_id", "area", "name", "kind", "reachable", "contact", "status", "phase", "program", "start", "end", "finished", "energy", "water", "last_program", "last_finished", "options"}
        assert set(tile["options"]) == {"color", "symbol", "animation", "show_end", "show_usage", "paused"}
        assert not [secret for secret in ("anna", "Geheime", washer.host, washer.mac) if secret in json.dumps(data)]
    await client.send_json_auto_id({"type": "vzug_panel/log", "device_id": washer.id})
    while (answer := await client.receive_json())["type"] != "result":
        pass
    assert answer["result"] == {"entries": []}


def test_only_the_panel_source_is_public() -> None:
    """Eine weitere Adresse ohne Anmeldung (oder ein statischer Pfad) muss hier bewusst eingetragen werden."""
    code = {path.name: path.read_text(encoding="utf-8") for path in INTEGRATION.glob("*.py")}
    assert {name: len(re.findall(r"requires_auth\s*=\s*False", text)) for name, text in code.items() if "requires_auth" in text} == {"panel.py": 1, "sounds.py": 0}
    assert not [name for name, text in code.items() if "async_register_static_paths" in text]


async def test_every_address_needs_a_login(hass: HomeAssistant, entry, hass_client_no_auth) -> None:
    """Am laufenden Server statt am Quelltext: ohne Anmeldung antwortet nur der Quelltext des Panels, auch Töne und Bilder nicht."""
    own = {resource.canonical for resource in hass.http.app.router.resources() if "vzug_panel" in resource.canonical}
    assert own == {"/vzug_panel_files/{name}", "/api/vzug_panel/sound/{repeat}/{name}.mp3"}
    client = await hass_client_no_auth()
    for address in ("/api/vzug_panel/sound/1/bell.mp3", "/api/vzug_panel/sound/1/bell.mp3?authSig=falsch", "/api/vzug_panel/sound/1/fehlt.mp3"):
        assert (await client.get(address)).status == 401
    for address in ("bell.mp3", "icon.png", "../sounds/bell-1.mp3"):
        assert (await client.get(f"/vzug_panel_files/{address}")).status == 404


async def test_no_file_access_in_the_event_loop(hass: HomeAssistant, setup, hass_client, monkeypatch) -> None:
    loop_thread, found = threading.get_ident(), []

    def watch(module, name: str) -> None:
        real = getattr(module, name)

        def wrapper(*args, **kwargs):
            if threading.get_ident() == loop_thread:
                frame = sys._getframe(1)
                if frame.f_code.co_filename.endswith("linecache.py"):
                    return real(*args, **kwargs)  # asyncio merkt sich im Testmodus, woher eine Aufgabe kommt
                # Der Aufruf kann über pathlib, wave oder glob gehen: zählt, wer sie gerufen hat
                while frame and frame.f_code.co_filename.startswith((sys.base_prefix, "<frozen")) and "site-packages" not in frame.f_code.co_filename:
                    frame = frame.f_back
                if frame and str(INTEGRATION) in frame.f_code.co_filename:
                    found.append(f"{Path(frame.f_code.co_filename).name}:{frame.f_lineno} {name}")
            return real(*args, **kwargs)

        monkeypatch.setattr(module, name, wrapper)

    # Zuerst einmal ohne Beobachtung: das Laden der Module selbst liest immer Dateien
    await setup()
    for module, name in ((builtins, "open"), (os, "stat"), (os, "scandir"), (os, "listdir")):
        watch(module, name)
    probe = compile("import pathlib; pathlib.Path('/').stat()", str(INTEGRATION / "probe.py"), "exec")
    exec(probe)
    assert found == ["probe.py:1 stat"], "die Beobachtung selbst wirkt nicht"
    found.clear()

    hass.data.pop("vzug_panel_static", None)
    assert await hass.config_entries.async_reload(hass.config_entries.async_entries("vzug_panel")[0].entry_id)
    washer = Appliance(hass)
    await washer.setup()
    client = await hass_client()
    for address in ("/vzug_panel_files/entry.js", "/api/vzug_panel/sound/2/bell.mp3"):
        assert (await client.get(address)).status == 200
    await hass.config.async_update(internal_url="http://192.0.2.1:8123")
    hass.states.async_set("media_player.kueche", "idle", {"volume_level": 0.2})
    for service in ("volume_set", "play_media", "media_stop"):
        record(hass, "media_player", service)

    async def sleep(_seconds: float) -> None:
        return

    monkeypatch.setattr("custom_components.vzug_panel.sounds._sleep", sleep)
    assert await hass.data[DATA_MANAGER].routines.speakers.async_play({"players": ["media_player.kueche"], "sound": "bell", "volume": 35, "repeat": 1})
    assert not found, found


def test_no_internals_of_other_integrations() -> None:
    """Fremde Daten nur über Zustände, Dienste und Verzeichnisse von Home Assistant, nie über `hass.data` oder interne Befehle. Einzige Ausnahme, vom Nutzer entschieden: live_tokens.py liest von `mobile_app`."""
    code = {path.name: path.read_text(encoding="utf-8") for folder in (INTEGRATION, INTEGRATION / "panel") for path in folder.glob("*.*") if path.suffix in (".py", ".js")}
    assert not [name for name, text in code.items() if re.search(r"hacs", text, re.IGNORECASE)]
    foreign = {(name, key) for name, text in code.items() for key in re.findall(r"hass\.data(?:\[|\.\w+\()\s*([^\],)]+)", text) if not key.startswith("DATA_")}
    assert foreign == {("live_tokens.py", '"mobile_app"')}
    assert not re.search(r"\bdel |stored(?:\[|\.(?!get\())", code["live_tokens.py"]), "nur lesen"
    # Nichts davon darf die Integration tun: Entitäten oder Einträge anderer ein- und ausschalten oder entfernen
    banned = r"disabled_by\s*=|hidden_by|async_set_disabled_by|er\.async_get\(\w+\)\.async_(?:update|remove)|config_entries/|config/entity_registry/update"
    assert not [name for name, text in code.items() if re.search(banned, text)]


@pytest.mark.parametrize("text", [
    "fe80::1", "[fe80::1]:80", "::1", "[::1]", "2001:db8::8a2e:370:7334", "2001:0db8:85a3:0000:0000:8a2e:0370:7334", "fe80::1%eth0", "[fe80::1%25eth0]:8009", "::ffff:192.0.2.1", "2001:db8::",
    "192.0.2.1:80", "fc:1b:ff:00:00:01", "http://tv.local:8009/x",
])
def test_addresses_are_blacked_out(text: str) -> None:
    assert _ADDRESS.sub("<address>", f"to {text} failed") == "to <address> failed"


@pytest.mark.parametrize("text", [
    "at 12:30:00", "12:30", "[12:30:00] x", "std::foo", "Class::method", "x::y", "a:b:c", "media_player.play_media", "timeout: 10", "error::", "ratio 1:2:3:4", "2026-12-24T10:11:12", "00:00:00:00",
])
def test_other_text_stays(text: str) -> None:
    assert _ADDRESS.sub("<address>", text) == text


async def test_credentials_never_leave_the_entry(hass: HomeAssistant, setup, hass_ws_client, caplog: pytest.LogCaptureFixture) -> None:
    """Weder im Panel noch in Zuständen oder im Log, auch nicht bei einem Ausfall und mit ausführlichem Log."""
    # Wie Home Assistant beim Start (bootstrap.py): httpx2 schriebe sonst jede Adresse ins Log
    caplog.set_level(logging.WARNING, logger="httpx2")
    # Zuletzt, denn jeder Aufruf setzt auch die Schwelle des Mitschnitts
    caplog.set_level(logging.DEBUG)
    washer = Appliance(hass, password="geheim")
    hass.config_entries.async_update_entry(washer.entry, data={**washer.entry.data, "username": "geheim-name", "password": "geheim"})
    await setup()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "vzug_panel/subscribe"})
    await client.receive_json()
    answer = await client.receive_json()
    assert len(answer["event"]["devices"]) == 1
    washer.reachable = False
    await washer.poll(3)
    states = [state.as_dict() for state in hass.states.async_all() if state.entity_id.startswith("sensor.waschmaschine")]
    assert states
    records = [record for record in caplog.records if record.name.startswith(("custom_components.vzug_panel", "httpx"))]
    assert any(record.levelno == logging.DEBUG for record in records), "das ausführliche Log fehlt im Mitschnitt"
    ours = "\n".join(record.getMessage() + str(record.exc_text or "") for record in records)
    assert "ConnectError" in ours
    text = json.dumps([answer, states], default=str) + ours
    assert not [value for value in ("geheim", washer.host, washer.mac, washer.mac.upper(), "11111 222222") if value in text]

"""
Zusagen zur Anmeldung, vollständig statt am Beispiel (Vorbild: Alarmageddon).

- Jeder WebSocket-Befehl verlangt einen Administrator; ein neuer Befehl ohne Eintrag in COMMANDS lässt die Tests scheitern.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, nie Daten des Nutzers.
- Zugangsdaten der V-ZUG-Geräte stehen nur im Konfigurationseintrag von Home Assistant, nie im Panel, in Zuständen oder im Log.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import re

import pytest
from homeassistant.components.websocket_api import DOMAIN as WS_DOMAIN
from homeassistant.core import HomeAssistant

from .common import Appliance

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel"

# Jeder Befehl mit einer gültigen kleinsten Nachricht
ROUTINE = {"name": "x", "device_id": "x", "event": "done", "steps": [{"type": "wait", "minutes": 1}]}
COMMANDS: dict[str, dict] = {
    "vzug_panel/subscribe": {},
    "vzug_panel/choices": {},
    "vzug_panel/save_device": {"device_id": "x", "options": {}},
    "vzug_panel/save_order": {"device_ids": ["x"]},
    "vzug_panel/save_routine": {"rev": 0, "routine": ROUTINE},
    "vzug_panel/delete_routine": {"rev": 0, "routine_id": "x"},
    "vzug_panel/test_routine": {"routine": ROUTINE},
    "vzug_panel/test_step": {"device_id": "x", "step": ROUTINE["steps"][0]},
    "vzug_panel/test_push": {"device_id": "x", "options": {}},
    "vzug_panel/acknowledge": {"device_id": "x"},
}


def test_every_command_is_listed(hass: HomeAssistant, entry) -> None:
    assert {name for name in hass.data[WS_DOMAIN] if name.startswith("vzug_panel/")} == set(COMMANDS)


@pytest.mark.parametrize("command", COMMANDS)
async def test_commands_need_an_admin(hass: HomeAssistant, entry, hass_ws_client, hass_read_only_access_token: str, command: str) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": command, **COMMANDS[command]})
    answer = await client.receive_json()
    assert answer["success"] is False and answer["error"]["code"] == "unauthorized"


def test_only_the_panel_source_is_public() -> None:
    """Eine weitere Adresse ohne Anmeldung (oder ein statischer Pfad) muss hier bewusst eingetragen werden."""
    code = {path.name: path.read_text(encoding="utf-8") for path in INTEGRATION.glob("*.py")}
    assert {name: len(re.findall(r"requires_auth\s*=\s*False", text)) for name, text in code.items() if "requires_auth" in text} == {"panel.py": 1, "sounds.py": 0}
    assert not [name for name, text in code.items() if "async_register_static_paths" in text]


async def test_credentials_never_leave_the_entry(hass: HomeAssistant, setup, hass_ws_client, caplog: pytest.LogCaptureFixture) -> None:
    """Weder im Panel noch in Zuständen oder im Log, auch nicht bei einem Ausfall und mit ausführlichem Log."""
    caplog.set_level(logging.DEBUG)
    # Wie Home Assistant beim Start (bootstrap.py): httpx2 schriebe sonst jede Adresse ins Log
    caplog.set_level(logging.WARNING, logger="httpx2")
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
    ours = "\n".join(record.getMessage() + str(record.exc_text or "") for record in caplog.records if record.name.startswith(("custom_components.vzug_panel", "httpx")))
    assert "ConnectError" in ours
    text = json.dumps([answer, states], default=str) + ours
    assert not [value for value in ("geheim", washer.host, washer.mac, washer.mac.upper(), "11111 222222") if value in text]

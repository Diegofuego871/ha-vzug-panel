"""
Zusagen zur Anmeldung, vollständig statt am Beispiel (Vorbild: Alarmageddon).

- Jeder WebSocket-Befehl verlangt einen Administrator; ein neuer Befehl ohne Eintrag in COMMANDS lässt die Tests scheitern.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, nie Daten des Nutzers.
- Zugangsdaten der V-ZUG-Geräte verlassen die Quell-Integration nie.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest
from homeassistant.components.websocket_api import DOMAIN as WS_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel"

# Jeder Befehl mit einer gültigen kleinsten Nachricht
ROUTINE = {"name": "x", "device_id": "x", "event": "done", "steps": [{"type": "wait", "minutes": 1}]}
COMMANDS: dict[str, dict] = {
    "vzug_panel/subscribe": {},
    "vzug_panel/choices": {},
    "vzug_panel/save_device": {"device_id": "x", "options": {}},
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


async def test_credentials_never_reach_the_panel(hass: HomeAssistant, setup, hass_ws_client) -> None:
    secrets = {"username": "geheim-name", "password": "geheim-wort", "base_url": "http://192.0.2.17"}
    source = MockConfigEntry(domain="vzug", title="Adora", data=secrets)
    source.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={("vzug", "1")}, name="Waschmaschine", serial_number="geheim-serie", configuration_url=secrets["base_url"]
    )
    await setup()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "vzug_panel/subscribe"})
    await client.receive_json()
    answer = await client.receive_json()
    assert len(answer["event"]["devices"]) == 1
    text = json.dumps(answer)
    assert not [value for value in (*secrets.values(), "geheim-serie") if value in text]

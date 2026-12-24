"""Dashboard-Karte: ihr Sensor zeigt dasselbe wie das Panel, für jeden Benutzer, und verrät nichts, was die Kachel nicht zeigt."""

from __future__ import annotations

from typing import Any

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.vzug_panel.const import DATA_MANAGER

from .common import Appliance

SHOWN = {"name", "kind", "reachable", "contact", "status", "phase", "program", "start", "end", "finished", "energy", "water", "last_program", "last_finished"}
DISPLAY = {"color", "symbol", "animation", "show_end", "show_usage", "paused"}


def entity(hass: HomeAssistant, domain: str, key: str, appliance: Appliance) -> str:
    found = er.async_get(hass).async_get_entity_id(domain, "vzug_panel", f"{appliance.mac}-{key}")
    assert found
    return found


def card(hass: HomeAssistant, appliance: Appliance) -> dict[str, Any]:
    """Die Attribute der Karte; sie müssen in jedem Zustand der Kachel im Panel entsprechen."""
    state = hass.states.get(entity(hass, "sensor", "card", appliance))
    assert state
    tile = next(item for item in hass.data[DATA_MANAGER].snapshot()["devices"] if item["id"] == appliance.id)
    assert state.state == tile["phase"]
    assert {key: state.attributes[key] for key in SHOWN} == {key: tile[key] for key in SHOWN}
    assert state.attributes["display"] == {key: tile["options"][key] for key in DISPLAY}
    # Nichts darüber hinaus: Empfänger, Raum, Modell und Adresse sieht nur ein Administrator im Panel
    assert set(state.attributes) - {"friendly_name", "icon", "device_class", "options"} == SHOWN | {"display"}
    return dict(state.attributes)


async def test_the_card_always_equals_the_tile(hass: HomeAssistant, setup) -> None:
    washer = Appliance(hass)
    await washer.setup()
    assert card(hass, washer)["phase"] == "idle"
    await washer.run(60)
    assert card(hass, washer)["program"] == "40°C Buntwäsche"
    await washer.note()
    await washer.standby()
    assert card(hass, washer)["phase"] == "done"

    manager = hass.data[DATA_MANAGER]
    await manager.settings.async_save_device(washer.id, {**manager.settings.device(washer.id), "name": "Unten", "color": "#2563eb", "recipients": ["notify.geheim"], "show_usage": False})
    manager.async_changed()
    await hass.async_block_till_done()
    shown = card(hass, washer)
    assert (shown["name"], shown["display"]["color"], shown["display"]["show_usage"]) == ("Unten", "#2563eb", False)
    assert "geheim" not in str(shown) and washer.host not in str(shown) and washer.mac not in str(shown).lower()


async def test_the_card_stays_when_the_appliance_is_gone(hass: HomeAssistant, setup) -> None:
    """Wie im Panel: "nicht erreichbar" statt einer leeren Karte."""
    washer = Appliance(hass)
    await washer.setup()
    washer.reachable = False
    await washer.poll(5)
    assert hass.states.get(entity(hass, "sensor", "status", washer)).state == "unavailable"
    assert card(hass, washer)["reachable"] is False


async def test_every_user_can_mark_it_as_unloaded(hass: HomeAssistant, setup) -> None:
    washer = Appliance(hass)
    await washer.setup()
    user = await hass.auth.async_create_user("Mia", group_ids=["system-users"])

    async def press() -> None:
        await hass.services.async_call("button", "press", {"entity_id": entity(hass, "button", "unloaded", washer)}, blocking=True, context=Context(user_id=user.id))
        await hass.async_block_till_done()

    await washer.run(60)
    await press()
    assert card(hass, washer)["phase"] == "running", "wirkt nur, wenn die Maschine fertig ist"
    await washer.note()
    await washer.standby()
    # Auch ohne Verbindung zum Gerät: es geht nur um die Wäsche
    washer.reachable = False
    await washer.poll(5)
    await press()
    assert card(hass, washer)["phase"] == "idle"

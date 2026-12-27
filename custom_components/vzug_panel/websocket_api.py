"""
WebSocket-Befehle des Panels. Fehler gehen als Schlüssel ans Panel, nie als Ausnahmetext.

Alles, was etwas ändert, auslöst oder Einstellungen zeigt, verlangt einen Administrator. Lesen dürfen alle Benutzer nur die Kacheln
(ws_subscribe, für sie in einer gekürzten Fassung) und das Protokoll (ws_log).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .calls import problems
from .const import DATA_MANAGER, DOMAIN, SERVICE_TIMEOUT
from .manager import Manager
from .notifier import async_send, notify_targets
from .settings import ACTIONS, DEVICE, EVENTS, ROUTINE, STEP, VISIT_DOMAINS, Conflict
from .sounds import SOUNDS
from .texts import text
from .visits import is_motion

type Connection = websocket_api.ActiveConnection
type Msg = dict[str, Any]


@callback
def async_register(hass: HomeAssistant) -> None:
    for command in (ws_subscribe, ws_choices, ws_save_device, ws_save_order, ws_save_areas, ws_save_routine, ws_delete_routine, ws_test_routine, ws_test_step, ws_test_push, ws_test_live, ws_log, ws_acknowledge):
        websocket_api.async_register_command(hass, command)


def _manager(hass: HomeAssistant, connection: Connection, msg: Msg) -> Manager | None:
    """Der laufende Verwalter; sonst geht "not_loaded" oder "unknown_device" an das Panel und das Ergebnis ist None."""
    manager: Manager | None = hass.data.get(DATA_MANAGER)
    if manager is None:
        connection.send_error(msg["id"], "not_loaded", "not_loaded")
        return None
    device_id = msg.get("device_id") or (msg.get("routine") or {}).get("device_id")
    if device_id is not None and device_id not in manager.tracker.machines:
        connection.send_error(msg["id"], "unknown_device", "unknown_device")
        return None
    return manager


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is None:
        return

    last: dict[str, Any] | None = None

    @callback
    def send(data: dict[str, Any]) -> None:
        nonlocal last
        # Bei jeder Abfrage neu entschieden: wer das Recht verliert, bekommt es sofort zu spüren. Sonst geht nur Neues ans Panel
        data = data if connection.user.is_admin else manager.view(data)
        if data != last:
            last = data
            connection.send_message(websocket_api.event_message(msg["id"], data))

    connection.subscriptions[msg["id"]] = manager.async_subscribe(send)
    connection.send_result(msg["id"])
    send(manager.snapshot())


# Melder ohne Art stehen auch zur Wahl; ausgeschlossen ist, was sicher keinen Besuch anzeigt (Batterie, Verbindung, Problem …)
VISIT_CLASSES = (None, "door", "garage_door", "garage", "gate", "motion", "moving", "occupancy", "opening", "presence", "vibration", "window")


def _area(hass: HomeAssistant, entity_id: str) -> str | None:
    """Name des Bereichs einer Entität, sonst jenes ihres Geräts."""
    entity = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get(entity.device_id) if entity and entity.device_id else None
    area = ar.async_get(hass).async_get_area((entity and entity.area_id) or (device and device.area_id) or "")
    return area.name if area else None


def _visits(hass: HomeAssistant, domain: str) -> list[dict[str, str | None]]:
    return [
        {"id": s.entity_id, "name": s.name, "kind": "motion" if is_motion(s) else "door", "area": _area(hass, s.entity_id)}
        for s in hass.states.async_all(domain)
        if domain == "cover" or s.attributes.get("device_class") in VISIT_CLASSES
    ]


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/choices"})
@websocket_api.require_admin
@callback
def ws_choices(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    """Auswahl für die Editoren: Telefone, Medienplayer, schaltbare Entitäten, Töne."""

    def names(domain: str) -> list[dict[str, str]]:
        return sorted(({"id": s.entity_id, "name": s.name} for s in hass.states.async_all(domain)), key=lambda item: item["name"].casefold())

    connection.send_result(
        msg["id"],
        {
            "notify": notify_targets(hass),
            "players": names("media_player"),
            "actions": {domain: {"services": list(services), "entities": names(domain)} for domain, services in ACTIONS.items()},
            "sounds": list(SOUNDS),
            "visits": sorted((item for domain in VISIT_DOMAINS for item in _visits(hass, domain)), key=lambda item: item["name"].casefold()),
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/save_device", vol.Required("device_id"): str, vol.Required("options"): DEVICE, vol.Optional("base"): DEVICE})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_device(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    """`base`: die Einstellungen, von denen das Panel ausging; ohne sie wird nicht verglichen."""
    if (manager := _manager(hass, connection, msg)) is not None:
        await _change(manager, connection, msg, lambda: manager.settings.async_save_device(msg["device_id"], msg["options"], msg.get("base")))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/save_order", vol.Required("device_ids"): vol.All([str], vol.Length(min=1, max=100), vol.Unique())})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_order(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is None:
        return
    if set(msg["device_ids"]) - set(manager.tracker.machines):
        connection.send_error(msg["id"], "unknown_device", "unknown_device")
        return
    await manager.settings.async_save_order(msg["device_ids"])
    manager.async_changed()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/save_areas", vol.Required("area_ids"): vol.All([vol.All(str, vol.Length(max=255))], vol.Length(min=1, max=100), vol.Unique())}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_areas(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    """Reihenfolge der Bereiche im Panel. Ein leerer Text steht für "ohne Bereich"; Home Assistant selbst bleibt, wie es ist."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    if {area_id for area_id in msg["area_ids"] if area_id} - set(ar.async_get(hass).areas):
        connection.send_error(msg["id"], "unknown_area", "unknown_area")
        return
    await manager.settings.async_save_areas(msg["area_ids"])
    manager.async_changed()
    connection.send_result(msg["id"])


async def _change(manager: Manager, connection: Connection, msg: Msg, save: Callable[[], Any]) -> None:
    try:
        await save()
    except Conflict:
        connection.send_error(msg["id"], "conflict", "conflict")
        return
    manager.async_changed()
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/save_routine", vol.Required("rev"): int, vol.Required("routine"): ROUTINE})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_routine(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is not None:
        await _change(manager, connection, msg, lambda: manager.settings.async_save_routine(msg["routine"], msg["rev"]))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/delete_routine", vol.Required("rev"): int, vol.Required("routine_id"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete_routine(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is not None:
        await _change(manager, connection, msg, lambda: manager.settings.async_delete_routine(msg["routine_id"], msg["rev"]))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/test_routine", vol.Required("routine"): ROUTINE})
@websocket_api.require_admin
@callback
def ws_test_routine(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    """Auch ungespeichert testbar. Bedingungen gelten nicht, Warten und Erinnern werden übersprungen, eine Gruppe läuft einmal."""
    if (manager := _manager(hass, connection, msg)) is not None:
        key = msg["routine"]["device_id"]
        manager.routines.async_run(msg["routine"], manager.tracker.machines[key], manager.tracker.cycles[key], test=True)
        connection.send_result(msg["id"])


def _test_result(connection: Connection, msg: Msg, ok: bool, found: list[tuple[str, str | None]]) -> None:
    """Misslingt ein Test, nennt das Panel den Grund als Schlüssel, nie den Text der Ausnahme."""
    # Beim Ton zählt jeder Medienplayer, nicht aber eine Lautstärke, die sich nicht stellen liess
    silent = [name for key, name in found if key == "test_player" and name]
    if ok and not silent:
        connection.send_result(msg["id"])
        return
    key, action = ("test_player", ", ".join(silent)) if silent else found[0] if found else ("test_failed", None)
    connection.send_error(msg["id"], "test_failed", "test_failed", translation_key=key, translation_domain=DOMAIN, translation_placeholders={"action": action, "count": str(SERVICE_TIMEOUT)} if action else None)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/test_step", vol.Required("device_id"): str, vol.Required("step"): STEP, vol.Optional("event", default="done"): vol.In(EVENTS)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test_step(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is None:
        return
    step, machine, message, again = msg["step"], manager.tracker.machines[msg["device_id"]], text(hass, "test"), msg["step"]["type"] == "remind"
    if again:
        step, message = {**step, "type": "push"}, text(hass, "remind")
    # again: ohne eigenen Inhalt nur der Satz, ohne die Restlaufzeit anderer Geräte
    sample = manager.notifier.sample(machine, "done" if again else msg["event"])
    problems.set(found := [])
    ok = step["type"] == "wait" or await manager.routines.async_step(step, machine, message, event=msg["event"], cycle=sample, again=again, test=True)
    _test_result(connection, msg, ok, found)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/test_push", vol.Required("device_id"): str, vol.Required("options"): DEVICE})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test_push(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is None:
        return
    # Mit dem Entwurf statt dem gespeicherten Stand: Farbe, Art, Details und Restlaufzeiten so, wie sie gerade eingestellt sind
    notifier, machine, options = manager.notifier, manager.tracker.machines[msg["device_id"]], msg["options"]
    payload = notifier.push_payload(machine, notifier.with_others(machine, notifier.test_message(machine, options), options), buttons=False, options=options)
    problems.set(found := [])
    ok = bool(await async_send(hass, msg["options"]["recipients"], payload))
    _test_result(connection, msg, ok, found)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/test_live", vol.Required("device_id"): str, vol.Required("options"): DEVICE})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test_live(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    """Antwortet, sobald der Probelauf auf einem Telefon begonnen hat; er läuft danach von selbst zu Ende."""
    if (manager := _manager(hass, connection, msg)) is None:
        return
    problems.set(found := [])
    ok = bool(await manager.notifier.async_test_live(manager.tracker.machines[msg["device_id"]], msg["options"]))
    _test_result(connection, msg, ok, found)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/log", vol.Required("device_id"): str})
@callback
def ws_log(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is not None:
        connection.send_result(msg["id"], {"entries": manager.log.entries(msg["device_id"])})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/acknowledge", vol.Required("device_id"): str})
@websocket_api.require_admin
@callback
def ws_acknowledge(hass: HomeAssistant, connection: Connection, msg: Msg) -> None:
    if (manager := _manager(hass, connection, msg)) is not None:
        manager.tracker.async_acknowledge(msg["device_id"])
        connection.send_result(msg["id"])

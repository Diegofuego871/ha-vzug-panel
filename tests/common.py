"""Nachgestellte V-ZUG-Geräte: sie beantworten die HTTP-Anfragen des echten Clients. Formate wie in den Testdaten von siku2/hass-vzug, Werte erfunden."""

from __future__ import annotations

from datetime import datetime, timedelta
import itertools
import math
from typing import Any

import httpx2
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vzug_panel.const import DATA_MANAGER, DOMAIN

_ids = itertools.count(1)
# Alle Geräte im nachgestellten Heimnetz, nach Adresse; conftest.py leert es vor jedem Test
NETWORK: dict[str, Appliance] = {}
GONE = ("unavailable", "unknown")


def respond(request: httpx2.Request) -> httpx2.Response:
    device = NETWORK.get(request.url.host)
    if device is None or not device.reachable:
        raise httpx2.ConnectError(f"no answer from {request.url}", request=request)
    return device.respond(request)


class Appliance:
    def __init__(self, hass: HomeAssistant, name: str = "Waschmaschine", model: str = "AdoraWash V6000", *, add: bool = True, password: str | None = None) -> None:
        number = next(_ids) % 250 + 1
        self.hass, self.name, self.model, self.password = hass, name, model, password
        self.mac, self.host = f"fc:1b:ff:00:00:{number:02x}", f"192.0.2.{number}"
        self.reachable = True
        self.program, self.status, self.state = "standby", "", None
        self.end: datetime | None = None
        self.notes: list[dict[str, str]] = []
        self.eco: dict[str, Any] = {"water": {"total": 6893.8, "program": 45.1}, "energy": {"total": 96.3, "program": 0.4}}
        self.answers: dict[str, httpx2.Response] = {}
        self.calls: list[str] = []
        NETWORK[self.host] = self
        self.entry = MockConfigEntry(domain=DOMAIN, title=name, unique_id=self.mac, data={"base_url": f"http://{self.host}"})
        if add:
            self.entry.add_to_hass(hass)

    # ----- Gerät -----

    def respond(self, request: httpx2.Request) -> httpx2.Response:
        if self.password and f'username="{self.password}-name"' not in request.headers.get("Authorization", ""):
            return httpx2.Response(401, headers={"WWW-Authenticate": 'Digest realm="t", qop="auth", nonce="abc", algorithm=MD5'})
        command = f"{request.url.path.strip('/')} {request.url.params['command']}"
        self.calls.append(command)
        if command in self.answers:
            return self.answers[command]
        left = math.ceil((self.end - dt_util.utcnow()).total_seconds() / 60) if self.end else 0
        awake = self.program != "standby"
        answers: dict[str, Any] = {
            "ai getMacAddress": self.mac.upper(),
            "ai getFWVersion": {"SW": "1.2.3"},
            "hh getZHMode": {"value": 2},
            "hh getDeviceInfo": {"model": "X", "description": self.model, "type": "WA", "name": self.name, "serialNumber": "11111 222222"},
            "ai getLastPUSHNotifications": self.notes[:10],
            "ai getDeviceStatus": {
                "DeviceName": self.name, "Serial": "11111 222222", "Inactive": "false" if awake else "true", "Program": self.program if self.program not in ("standby", "active") else "",
                "Status": self.status, "ProgramEnd": {"End": f"{left // 60}h{left % 60:02d}" if left > 0 else "", "EndType": "0"},
            },
            "hh getEcoInfo": self.eco,
        }
        if self.state is not None:
            answers["hh getProgram"] = [{"id": 50, "status": self.state} if self.state != "idle" else {"status": "idle"}]
        if command not in answers:
            return httpx2.Response(200, json={"error": {"code": 404}})
        answer = answers[command]
        return httpx2.Response(200, text=answer) if isinstance(answer, str) else httpx2.Response(200, json=answer)

    # ----- Bedienen -----

    async def setup(self) -> None:
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()

    async def set(self, **values: Any) -> None:
        """Werte ändern und wie nach der nächsten Abfrage weitermachen."""
        if values.get("program") in GONE:
            self.reachable = False
        elif "program" in values:
            self.reachable, self.program = True, values["program"]
        if "program_end" in values and values["program_end"] not in GONE:
            self.end = values["program_end"]
        if "status" in values and values["status"] not in GONE:
            self.status = values["status"] or ""
        if "state" in values:
            self.state = values["state"]
        if "last_notification" in values:
            self.reachable = True
            text, stamp = values["last_notification"]
            self.notes.insert(0, {"date": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "message": text})
        await self.poll(1 if self.reachable else 3)

    async def poll(self, times: int = 1) -> None:
        for _ in range(times):
            self.appliance._probed = None
            await self.appliance.async_refresh()
        await self.hass.async_block_till_done()

    async def standby(self) -> None:
        await self.set(program_end=None, status=None, program="standby")

    async def run(self, minutes: int = 60, program: str = "40°C Buntwäsche") -> None:
        await self.set(program_end=dt_util.utcnow() + timedelta(minutes=minutes), program=program)

    async def note(self, text: str = "Programm 40°C Buntwäsche beendet – Energie: 0,4kWh, Wasser: 102ℓ") -> None:
        await self.set(last_notification=(text, dt_util.utcnow()))

    # ----- Ablesen -----

    @property
    def appliance(self) -> Any:
        return self.entry.runtime_data

    @property
    def id(self) -> str:
        return next(iter(dr.async_get(self.hass).async_get_devices(identifiers={(DOMAIN, self.mac)}))).id

    @property
    def cycle(self) -> dict[str, Any]:
        return self.hass.data[DATA_MANAGER].tracker.cycles[self.id]


async def advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    """Zeit in Minutenschritten vorstellen, damit auch der Minutentakt läuft."""
    while seconds > 0:
        step = min(60, seconds)
        freezer.tick(step)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
        seconds -= step


def record(hass: HomeAssistant, domain: str, service: str) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    async def handle(call: ServiceCall) -> None:
        calls.append(dict(call.data))

    hass.services.async_register(domain, service, handle)
    return calls

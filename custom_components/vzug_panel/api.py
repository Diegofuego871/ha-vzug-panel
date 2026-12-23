"""
Spricht mit einem V-ZUG-Gerät im Heimnetz ("/ai" und "/hh", HTTP mit Digest-Anmeldung).

Befehle und Eigenheiten der Geräte stammen aus siku2/hass-vzug.
Portions Copyright (c) 2023 Simon Berger, MIT License, see LICENSE-hass-vzug.txt.

Adresse, Benutzername und Passwort stehen nie in einem Fehlertext oder im Log.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
import time
from typing import Any
import urllib.parse

import httpx2
from yarl import URL

from homeassistant.util.ssl import get_default_no_verify_context

RETRY_DELAY = 2.0
TIMEOUT = 10.0


class ApiError(Exception):
    """Das Gerät ist nicht erreichbar oder antwortet nicht brauchbar. Der Text nennt nur den Befehl und die Art des Fehlers."""


class AuthFailed(ApiError):
    """Benutzername oder Passwort fehlt oder stimmt nicht."""


class NotSupported(ApiError):
    """Dieses Gerät kennt den Befehl nicht."""


@dataclass(slots=True)
class Meta:
    mac: str
    name: str
    model: str
    kind: str
    """Art aus "getDeviceInfo": WA, GS, BO, ST, GK, KS; leer bei älteren Geräten"""


def parse_url(host: str) -> URL | None:
    """"192.168.1.42", "geraet.local" oder eine ganze Adresse; None, wenn es keine ist. Zugangsdaten in der Adresse sind nicht erlaubt."""
    host = host.strip()
    try:
        url = URL(host if "://" in host else f"http://{host}")
        port = url.port
    except ValueError:
        return None
    if url.scheme not in ("http", "https") or not url.host or port is None or url.user or url.password or any(c.isspace() for c in host):
        return None
    return url.origin()


def _loads(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        # Manche Geräte schneiden eine lange Meldungsliste mitten im letzten Eintrag ab: die vollständigen behalten
        end = text.rfind("}")
        if not text.lstrip().startswith("[") or end < 0:
            raise
        return json.loads(f"{text[: end + 1]}]")


class Client:
    def __init__(self, url: URL | str, username: str | None = None, password: str | None = None) -> None:
        self._url = URL(url)
        self._auth = httpx2.DigestAuth(username, password) if username and password else None
        # Die Geräte vertragen keine gleichzeitigen Anfragen (hass-vzug Issue 165): eine Verbindung, eine Anfrage aufs Mal
        self._lock = asyncio.Lock()
        self._client = self._create()

    def _create(self) -> httpx2.AsyncClient:
        # Geräte mit https haben ein selbst ausgestelltes Zertifikat, darum ohne Prüfung
        return httpx2.AsyncClient(
            auth=self._auth, verify=get_default_no_verify_context(), timeout=TIMEOUT, limits=httpx2.Limits(max_connections=1, max_keepalive_connections=1), follow_redirects=False
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, url: str) -> httpx2.Response:
        async with self._lock:
            try:
                return await self._client.get(url)
            except httpx2.PoolTimeout:
                # Niemand sonst nutzt die Verbindung: sie hängt für immer, also neu beginnen
                old, self._client = self._client, self._create()
                await old.aclose()
                raise

    async def command(self, component: str, command: str, value: str | None = None, *, attempts: int = 3, kind: type | None = dict) -> Any:
        """Einen Befehl ausführen. `kind` ist der erwartete Typ der Antwort; None gibt den Text zurück."""
        params = {"command": command}
        if value is not None:
            params["value"] = value
        params["_"] = str(int(time.time() * 1000))
        # Reihenfolge und %20 statt + wie die Weboberfläche des Geräts: manche Geräte sind da streng
        url = f"{self._url / component}?{urllib.parse.urlencode(params, quote_via=urllib.parse.quote)}"
        error = ApiError(f"{command}: no attempt")
        for attempt in range(attempts):
            await asyncio.sleep(attempt * RETRY_DELAY)
            try:
                response = await self._get(url)
            except httpx2.HTTPError as err:
                # Nie den Text der Ausnahme: er enthält die Adresse
                error = ApiError(f"{command}: {type(err).__name__}")
                continue
            if response.status_code == 401:
                raise AuthFailed(f"{command}: login refused")
            if 400 <= response.status_code < 500:
                raise NotSupported(f"{command}: HTTP {response.status_code}")
            if response.status_code != 200:
                error = ApiError(f"{command}: HTTP {response.status_code}")
                continue
            if kind is None:
                return response.text
            try:
                data = _loads(response.text) if response.text.strip() else None
            except ValueError:
                error = ApiError(f"{command}: invalid JSON")
                continue
            if isinstance(data, dict) and "error" in data:
                # Manche Geräte melden Fehler mit HTTP 200
                code = data["error"].get("code") if isinstance(data["error"], dict) else None
                if code == 404:
                    raise NotSupported(f"{command}: error 404")
                error = ApiError(f"{command}: error in the answer")
                continue
            if data is None and kind is list:
                return []
            if not isinstance(data, kind):
                error = ApiError(f"{command}: unexpected answer")
                continue
            return data
        raise error

    async def optional(self, component: str, command: str, value: str | None = None, *, kind: type = dict, attempts: int = 2) -> Any:
        """Wie `command`, aber leer statt Fehler. Eine abgelehnte Anmeldung bleibt ein Fehler."""
        try:
            return await self.command(component, command, value, kind=kind, attempts=attempts)
        except AuthFailed:
            raise
        except ApiError:
            return kind()

    # ----- Lesen -----

    async def meta(self, *, attempts: int = 3) -> Meta:
        # Einige Geräte (AdoraWash V2000) beantworten "getDeviceStatus" erst, wenn jemand das hh-Modul geweckt hat
        await self.optional("hh", "getZHMode", attempts=1)
        mac = (await self.command("ai", "getMacAddress", kind=None, attempts=attempts)).strip()
        info = await self.optional("hh", "getDeviceInfo")
        if info:
            return Meta(mac, str(info.get("name") or "").strip(), str(info.get("description") or info.get("model") or "").strip(), str(info.get("type") or ""))
        status = await self.command("ai", "getDeviceStatus", attempts=attempts)
        model = (await self.command("ai", "getModelDescription", kind=None, attempts=attempts)).strip()
        return Meta(mac, str(status.get("DeviceName") or "").strip(), model, "")

    async def status(self) -> dict[str, Any]:
        """Weckt das Gerät; es bleibt danach rund 20 Sekunden wach."""
        return await self.command("ai", "getDeviceStatus")

    async def notifications(self) -> list[dict[str, Any]]:
        """Die letzten Meldungen, neuste zuerst. Weckt das Gerät nicht."""
        try:
            data = await self.command("ai", "getLastPUSHNotifications", kind=list)
        except NotSupported:
            return []  # etwa CombairSteamer V6000 nach einem Update
        return [item for item in data if isinstance(item, dict) and isinstance(item.get("date"), str) and isinstance(item.get("message"), str)]

    async def eco(self) -> dict[str, Any]:
        """Zählerstände. Nur Nullen heissen "gerade keine Daten" und ergeben ein leeres Ergebnis."""
        await self.optional("hh", "getZHMode", attempts=1)  # ohne diese Anfrage davor kommen von manchen Geräten Nullen
        data = await self.optional("hh", "getEcoInfo")
        totals = [part.get("total") for part in (data.get("water"), data.get("energy")) if isinstance(part, dict)]
        return data if any(totals) else {}

    async def program_status(self) -> str | None:
        """Zustand des gewählten oder laufenden Programms, etwa "active" oder "timed"; "idle", wenn keines gewählt ist."""
        for program in await self.command("hh", "getProgram", kind=list, attempts=1):
            if isinstance(program, dict) and isinstance(program.get("id"), int) and program.get("status") != "idle":
                return str(program.get("status"))
        return "idle"

    async def firmware(self) -> str | None:
        version = (await self.optional("ai", "getFWVersion")).get("SW")
        return str(version) if version else None

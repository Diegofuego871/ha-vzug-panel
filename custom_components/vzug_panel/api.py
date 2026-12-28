"""
Spricht mit einem V-ZUG-Gerät im Heimnetz ("/ai" und "/hh", HTTP mit Digest-Anmeldung).

Adresse, Benutzername und Passwort stehen nie in einem Fehlertext oder im Log.
"""

from __future__ import annotations

import asyncio
import codecs
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
import itertools
import json
import math
import re
import time
from typing import Any
import unicodedata
import urllib.parse

import httpx2
from yarl import URL

from homeassistant.helpers import device_registry as dr
from homeassistant.util.ssl import get_default_no_verify_context

RETRY_DELAY = 2.0
TIMEOUT = 10.0
# Das Zeitlimit oben gilt je Lesevorgang: für die ganze Antwort zählen Dauer und Grösse. Echte Antworten haben wenige KB
WHOLE_TIMEOUT, WHOLE_BYTES = 30.0, 1024 * 1024
# So viele Einstellungen oder Programme hat kein echtes Gerät, so lange Namen auch nicht
MOST, LONGEST = 200, 100
# Echte Geräte liefern rund zehn Meldungen; jede kostet bei jeder Abfrage Zeit und kann einen Eintrag im Protokoll ergeben
NOTES = 50
# So lange darf der Aufbau der ersten Verbindung dauern, während Home Assistant startet: es wartet auf jedes Gerät
START_CONNECT = 3.0
# Kennung der Waschmittel ab hh 1.12 und der Text, den "setdetergent…" erwartet
OPTIDOS = {
    "BABY": "Baby detergent", "UNIVERSAL": "Universal detergent", "MILD": "Delicates detergent", "SOFTENER": "Fabric conditioner", "COLOR": "Colour detergent",
    "WOOL": "Woollens detergent", "BLACK": "Detergent for blacks", "WHITE": "Detergent for whites", "OUTDOOR": "Outdoor garm. deterg", "NO_DETERGENT": "No detergent",
}


class ApiError(Exception):
    """Das Gerät ist nicht erreichbar oder antwortet nicht brauchbar. Der Text nennt nur den Befehl und die Art des Fehlers."""


class Unreachable(ApiError):
    """Es kam keine Verbindung zustande, etwa weil das Gerät am Wandschalter aus ist."""


class Stranger(ApiError):
    """Unter der Adresse antwortet ein anderes Gerät."""

    def __init__(self) -> None:
        super().__init__("another appliance answers at this address")


class AuthFailed(ApiError):
    """Benutzername oder Passwort fehlt oder stimmt nicht."""


class Refused(ApiError):
    """Das Gerät hat verstanden, lehnt aber ab, etwa weil V-ZUG-Home nur anzeigen darf."""


class NotSupported(Refused):
    """Dieses Gerät kennt den Befehl nicht."""


type Version = tuple[int, ...]
READS = itertools.count()
# Sechs Hexpaare. Leerzeichen, Unterstrich und Gemischtes kennt `format_mac` nicht und lässt es, wie es ist
MAC = re.compile(r"(?:[0-9a-f]{2}[:. _-]){5}[0-9a-f]{2}", re.IGNORECASE)
SURROGATE = re.compile(r"\\ud[89a-f]", re.IGNORECASE)


@dataclass(slots=True)
class Meta:
    mac: str
    name: str
    model: str
    kind: str
    """Art aus "getDeviceInfo": WA, GS, BO, ST, GK, KS; leer bei älteren Geräten"""
    api: Version | None = None


@dataclass(slots=True)
class Option:
    """Eine Einstellung, Anzeige oder Aktion, die das Gerät selbst anbietet. Der Name kommt vom Gerät, in dessen Sprache."""

    key: str
    command: str
    type: str
    """boolean, selection, range, status oder action"""
    name: str
    value: str | None
    alterable: bool = True
    options: list[str] = field(default_factory=list)
    low: float = 0
    high: float = 0
    read: int = field(default_factory=lambda: next(READS), compare=False)
    """Reihenfolge des Lesens und Schreibens: der jüngste Wert gilt"""


def parse_version(raw: Any) -> Version | None:
    """"1.12.0" ergibt (1, 12, 0)."""
    parts = str(raw).strip().split(".")
    try:
        # Mehr Teile oder Ziffern hat keine echte Fassung, und Home Assistant könnte sie nicht speichern
        return tuple(int(part) for part in parts) if 2 <= len(parts) <= 9 and all(len(part) <= 9 for part in parts) else None
    except ValueError:
        return None


def same_mac(one: str, other: str) -> bool:
    """Gleiche Adresse, egal wie sie geschrieben ist."""
    first, second = (re.sub(r"[^0-9a-f]", "", mac.casefold()) for mac in (one, other))
    return first == second


def _whole_number(digits: str) -> int | float:
    """Ganze Zahlen über 64 Bit kann Home Assistant nicht speichern."""
    return int(digits) if len(digits) <= 18 else float(digits)


def clean(text: Any) -> str:
    """Eine Zeile ohne doppelte Leerzeichen und ohne Zeichen, die nur das Gerät zeigen kann: Symbole seiner eigenen Schrift (Co), Unbelegtes, Halbe und Steuerzeichen."""
    return " ".join("".join(" " if unicodedata.category(c) in ("Co", "Cn", "Cs", "Cc") else c for c in str(text or "")).split())


def clean_lines(text: Any) -> str:
    """Wie `clean`, die Zeilen bleiben erhalten."""
    return "\n".join(line for part in str(text or "").splitlines() if (line := clean(part)))


def readable(command: str) -> str:
    """"ecomXstatXtotal" ergibt "Ecom stat total": für Befehle ohne Beschreibung."""
    name = " ".join(word for word in re.split(r"(?<=[a-z0-9])X(?=[A-Za-z0-9])|_+", command) if word) or command
    return name.capitalize() if name.isupper() else name[0].upper() + name[1:]


def finite(value: Any) -> bool:
    try:
        return isinstance(value, int | float) and math.isfinite(value)
    except OverflowError:  # eine ganze Zahl, die keine Kommazahl mehr fasst
        return False


def _limits(raw: Any) -> tuple[float, float] | None:
    """Kleinster und grösster Wert eines Reglers; None, wenn einer fehlt oder keine brauchbare Zahl ist."""
    try:
        low, high = sorted(float(item) for item in raw)
    except TypeError, ValueError, OverflowError:
        return None
    return (low, high) if finite(low) and finite(high) else None


def compact(value: Any) -> str:
    """JSON ohne Leerzeichen: mit Leerzeichen lehnt das Gerät "setProgram" ab."""
    return json.dumps(value, separators=(",", ":"))

def parse_url(host: str) -> URL | None:
    """"192.168.1.42", "geraet.local" oder eine ganze Adresse; None, wenn es keine ist. Zugangsdaten in der Adresse sind nicht erlaubt."""
    host = host.strip()
    try:
        url = URL(host if "://" in host else f"http://{host}")
        if url.scheme not in ("http", "https") or not url.host or url.port is None or url.user or url.password or any(c.isspace() for c in host):
            return None
        # Was httpx2 ablehnt, etwa "192.0.2.999" oder ein Steuerzeichen, scheiterte sonst erst beim Verbinden
        httpx2.URL(str(url.origin()))
        return url.origin()
    except ValueError, IndexError, httpx2.InvalidURL:
        return None


def _text(response: httpx2.Response, content: bytes) -> str:
    charset = response.charset_encoding or "utf-8"
    try:
        # "punycode" liest Python mit quadratischem Aufwand: 1 MB hielte Home Assistant viele Sekunden an. Verglichen wird der Name, den Python daraus macht
        text = content.decode("utf-8" if codecs.lookup(charset).name == "punycode" else charset, "replace")
    except LookupError, UnicodeError, ValueError:
        text = content.decode("utf-8", "replace")
    # "utf-7" kann halbe Zeichenpaare liefern
    return text.encode("utf-8", "replace").decode("utf-8")


class _Discarded(httpx2.AsyncByteStream):
    """Der Inhalt einer Aufforderung zur Anmeldung: niemand braucht ihn, httpx2 läse ihn aber ohne Grenze in den Speicher."""

    def __init__(self, stream: httpx2.AsyncByteStream) -> None:
        self._stream = stream

    async def __aiter__(self) -> AsyncIterator[bytes]:
        size = 0
        async for part in self._stream:
            size += len(part)
            if size > WHOLE_BYTES:
                raise httpx2.ReadError("too large")
        yield b""

    async def aclose(self) -> None:
        await self._stream.aclose()


async def _discard(response: httpx2.Response) -> None:
    if response.status_code == 401 and isinstance(response.stream, httpx2.AsyncByteStream):
        response.stream = _Discarded(response.stream)


HOOKS = {"response": [_discard]}


def _deep(data: Any, left: int = 50) -> bool:
    """Tiefer verschachtelt als jede echte Antwort, und tiefer, als Home Assistant speichern kann."""
    return not left or any(_deep(item, left - 1) for item in (data.values() if isinstance(data, dict) else data if isinstance(data, list) else ()))


def _parse(text: str) -> Any:
    # NaN und Infinity sind kein JSON, Python liest sie trotzdem
    data = json.loads(text, parse_constant=lambda _: None, parse_int=_whole_number)
    if _deep(data):
        raise ValueError("too deep")
    if SURROGATE.search(text):
        # Ein halbes Zeichenpaar kann Home Assistant nicht speichern; ganze bleiben, wie sie sind
        return json.loads(json.dumps(data, ensure_ascii=False).encode("utf-8", "replace"))
    return data


def _loads(text: str) -> Any:
    try:
        return _parse(text)
    except ValueError:
        # Manche Geräte schneiden eine lange Meldungsliste mitten im letzten Eintrag ab: die vollständigen behalten
        end = text.rfind("}")
        if not text.lstrip().startswith("[") or end < 0:
            raise
        return _parse(f"{text[: end + 1]}]")


class Client:
    def __init__(self, url: URL | str, username: str | None = None, password: str | None = None) -> None:
        self._url = URL(url)
        self._auth = httpx2.DigestAuth(username, password) if username and password else None
        # Die Geräte vertragen keine gleichzeitigen Anfragen: eine Verbindung, eine Anfrage aufs Mal
        self._lock = asyncio.Lock()
        self._client = self._create()
        self.hh: Version | None = None
        self.ai: Version | None = None
        self.zh_mode: int | None = None
        """V-ZUG-Home am Gerät: 0 aus, 1 nur anzeigen, 2 bedienen und anzeigen"""
        self._no_categories = False
        self.roused: float | None = None
        """Wann (time.monotonic) zuletzt eine Anfrage hinausging, die das Gerät weckt"""

    def _create(self) -> httpx2.AsyncClient:
        # Geräte mit https haben ein selbst ausgestelltes Zertifikat, darum ohne Prüfung
        limits = httpx2.Limits(max_connections=1, max_keepalive_connections=1)
        return httpx2.AsyncClient(auth=self._auth, verify=get_default_no_verify_context(), timeout=TIMEOUT, limits=limits, follow_redirects=False, event_hooks=HOOKS)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, url: str) -> tuple[int, str]:
        """Status und Text der Antwort."""
        async with self._lock:
            if self._client.is_closed:
                raise ApiError("closed")  # entladen, während diese Anfrage wartete
            try:
                async with asyncio.timeout(WHOLE_TIMEOUT), self._client.stream("GET", url) as response:
                    content = bytearray()
                    async for part in response.aiter_bytes():
                        content += part
                        if len(content) > WHOLE_BYTES:
                            raise httpx2.ReadError("too large", request=response.request)
                    return response.status_code, _text(response, bytes(content))
            except TimeoutError as err:
                raise httpx2.ReadTimeout("too slow") from err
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
        if component == "hh" or command == "getDeviceStatus":
            self.roused = time.monotonic()
        error = ApiError(f"{command}: no attempt")
        for attempt in range(attempts):
            await asyncio.sleep(attempt * RETRY_DELAY)
            try:
                status, text = await self._get(url)
            except httpx2.HTTPError as err:
                # Nie den Text der Ausnahme: er enthält die Adresse
                error = (Unreachable if isinstance(err, httpx2.ConnectError | httpx2.ConnectTimeout) else ApiError)(f"{command}: {type(err).__name__}")
                continue
            except ApiError as err:
                raise ApiError(f"{command}: {err}") from None
            except (ValueError, NotImplementedError) as err:
                # Eine Aufforderung zur Anmeldung, die httpx2 nicht versteht
                error = ApiError(f"{command}: {type(err).__name__}")
                continue
            if status == 401:
                raise AuthFailed(f"{command}: login refused")
            if 400 <= status < 500:
                raise NotSupported(f"{command}: HTTP {status}")
            if status != 200:
                error = ApiError(f"{command}: HTTP {status}")
                continue
            try:
                data = _loads(text) if text.strip() else None
            except ValueError, RecursionError:
                if kind is None:
                    return text
                error = ApiError(f"{command}: invalid JSON")
                continue
            if isinstance(data, dict) and "error" in data:
                # Manche Geräte melden Fehler mit HTTP 200
                code = data["error"].get("code") if isinstance(data["error"], dict) else None
                if code == 404:
                    raise NotSupported(f"{command}: error 404")
                if isinstance(code, int | float) and 400 <= code < 500:
                    raise Refused(f"{command}: error {code}")
                error = ApiError(f"{command}: error in the answer")
                continue
            if kind is None:
                return text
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

    async def meta(self, *, attempts: int = 3, connect: float = TIMEOUT) -> Meta:
        """Wer das Gerät ist. `connect` begrenzt nur den Aufbau der ersten Verbindung."""
        self._client.timeout = httpx2.Timeout(TIMEOUT, connect=connect)
        try:
            # Einige Geräte (AdoraWash V2000) beantworten "getDeviceStatus" erst, wenn jemand das hh-Modul geweckt hat
            await self.command("hh", "getZHMode", attempts=1)
        except AuthFailed:
            raise
        except ApiError as err:
            # Ohne Verbindung wartete auch jede weitere Anfrage vergebens
            if isinstance(err, Unreachable) and attempts == 1:
                raise
        finally:
            self._client.timeout = httpx2.Timeout(TIMEOUT)
        mac = await self.mac(attempts=attempts)
        info = await self.optional("hh", "getDeviceInfo")
        if info:
            name, model = str(info.get("name") or "").strip()[:LONGEST], str(info.get("description") or info.get("model") or "").strip()[:LONGEST]
            return Meta(mac, name, model, str(info.get("type") or "")[:LONGEST], parse_version(info.get("apiVersion")))
        status = await self.command("ai", "getDeviceStatus", attempts=attempts)
        model = (await self.command("ai", "getModelDescription", kind=None, attempts=attempts)).strip()
        return Meta(mac, str(status.get("DeviceName") or "").strip()[:LONGEST], model[:LONGEST], "")

    async def mac(self, *, attempts: int = 1) -> str:
        mac = (await self.command("ai", "getMacAddress", kind=None, attempts=attempts)).strip()
        # Ohne MAC wäre das Gerät nach einem Wechsel der Adresse nicht wiederzuerkennen; dann ist es kein V-ZUG-Gerät
        if not MAC.fullmatch(dr.format_mac(mac)):
            raise ApiError("getMacAddress: unexpected answer")
        return mac

    async def versions(self, meta: Meta) -> None:
        """Stand der beiden Schnittstellen. Wer "getAPIVersion" und "getDeviceInfo" nicht kennt, ist ein altes Gerät."""
        self.ai = parse_version((await self.optional("ai", "getAPIVersion", attempts=1)).get("value"))
        self.hh = parse_version((await self.optional("hh", "getAPIVersion", attempts=1)).get("value")) or meta.api
        if self.hh is None and not meta.kind:
            self.hh = (1, 0, 0)

    def hh_supports(self, *version: int) -> bool:
        return self.hh is None or self.hh >= version

    async def status(self) -> dict[str, Any]:
        """Weckt das Gerät; es bleibt danach rund 20 Sekunden wach."""
        return await self.command("ai", "getDeviceStatus")

    async def notifications(self) -> list[dict[str, Any]]:
        """Die letzten Meldungen, neuste zuerst. Weckt das Gerät nicht."""
        try:
            data = await self.command("ai", "getLastPUSHNotifications", kind=list)
        except NotSupported:
            return []  # etwa CombairSteamer V6000 nach einem Update
        return [item for item in data if isinstance(item, dict) and isinstance(item.get("date"), str) and isinstance(item.get("message"), str)][:NOTES]

    async def eco(self) -> dict[str, Any]:
        """Zählerstände. Nur Nullen heissen "gerade keine Daten" und ergeben ein leeres Ergebnis; einen einzelnen ersetzt `counted`."""
        # Ohne diese Anfrage davor kommen von manchen Geräten Nullen
        mode = (await self.optional("hh", "getZHMode", attempts=1)).get("value")
        self.zh_mode = mode if isinstance(mode, int) and mode in (0, 1, 2) else self.zh_mode
        data = {key: part for key, part in (await self.optional("hh", "getEcoInfo")).items() if isinstance(part, dict)}
        return data if any(data.get(key, {}).get("total") for key in ("water", "energy")) else {}

    async def program(self) -> dict[str, Any] | None:
        """Das gewählte oder laufende Programm; None, wenn keines gewählt ist. Bei Geräten mit mehreren Zonen das erste."""
        for program in await self.command("hh", "getProgram", kind=list, attempts=1):
            if isinstance(program, dict) and isinstance(program.get("id"), int) and program.get("status") != "idle":
                return program
        return None

    async def errors(self) -> list[str]:
        """Fehler, die das Gerät anzeigt. "errors" gilt nur, wenn es "displayedErrors" nicht kennt: es enthält sonst auch interne."""
        if not self.hh_supports(1, 5):
            return []
        data = await self.optional("hh", "getDeviceStatus")
        found = data.get("displayedErrors", data.get("errors"))
        return [str(item)[:LONGEST] for item in found[:20]] if isinstance(found, list) else []

    # ----- Software und Cloud -----

    async def firmware(self) -> dict[str, Any]:
        """Enthält auch die Seriennummer: nur einzelne Werte weitergeben."""
        return await self.optional("ai", "getFWVersion")

    async def update_status(self) -> dict[str, Any]:
        return await self.optional("ai", "getUpdateStatus")

    async def cloud(self) -> dict[str, Any]:
        return await self.optional("ai", "getCloudStatus") if self.ai and self.ai >= (1, 6) else {}

    async def check_update(self) -> None:
        await self.command("ai", "checkUpdate", attempts=2, kind=None)

    async def install(self, component: str) -> None:
        """"AI" ist das Netzwerkmodul, "HHG" das Gerät selbst."""
        await self.command("ai", {"AI": "doAIUpdate", "HHG": "doHHGUpdate"}[component], attempts=1, kind=None)

    # ----- Einstellungen des Geräts -----

    async def options(self, washer: bool) -> dict[str, Option]:
        """Alles, was das Gerät in seinen Benutzereinstellungen anbietet. Rund 20 Anfragen."""
        found: dict[str, Option] = {}
        for category in await self._categories():
            group: dict[str, Option] = {}
            for command in await self.command("hh", "getCommands", category, kind=list):
                if len(found) + len(group) >= MOST:
                    break
                if isinstance(command, str) and len(command) <= LONGEST and (option := await self._option(f"{category}-{command}", command)):
                    group[command] = option
            # "Löschen" hat keinen eigenen Namen: ihn vom Zähler nehmen, zu dem es gehört
            for option in group.values():
                if not option.name:
                    owner = max((o for o in group.values() if o.name and option.command.startswith(o.command)), key=lambda o: len(o.command), default=None)
                    option.name = (f"{owner.name}: {option.value}" if owner and option.value and option.type == "action" else readable(option.command))[: 2 * LONGEST]
            found.update({option.key: option for option in group.values()})
        return {**found, **(await self._optidos() if washer else {})}

    async def _categories(self) -> list[str]:
        # Ein beschäftigtes Gerät meldet fälschlich keine; andere (AdoraWash V4000) haben wirklich keine
        for delay in (0, 0.5, 1):
            await asyncio.sleep(delay * RETRY_DELAY)
            try:
                found = [item for item in await self.command("hh", "getCategories", kind=list) if isinstance(item, str) and len(item) <= LONGEST][:MOST]
            except NotSupported:
                return []
            if found or self._no_categories:
                break
        self._no_categories = not found
        return found

    async def _option(self, key: str, command: str) -> Option | None:
        try:
            raw = await self.command("hh", "getCommand", command)
        except Refused:
            return None  # im Ruhezustand lehnen manche Geräte einzelne Befehle ab
        kind = raw.get("type")
        if kind not in ("boolean", "selection", "range", "status", "action"):
            return None
        value = raw.get("value")
        option = Option(key, command, kind, clean(raw.get("description"))[:LONGEST], None if value is None else str(value), raw.get("alterable") is not False)
        if kind in ("status", "action"):
            option.value = clean(value)
        elif kind == "selection":
            try:
                option.options = [str(item) for item in raw.get("options") or []][:MOST]
            except TypeError:
                return None
        elif kind == "range":
            if (limits := _limits(raw.get("minMax"))) is None:
                return None
            option.low, option.high = limits
        return option

    async def _setting(self, name: str) -> tuple[dict[str, Any], int]:
        value = (await self.optional("hh", "getUserSettings", compact({"id": name}))).get("value")
        return value if isinstance(value, dict) else {}, next(READS)

    async def _optidos(self) -> dict[str, Option]:
        """Die Waschmittelfächer stehen nicht im Verzeichnis der Einstellungen, werden aber gleich geschrieben."""
        found: dict[str, Option] = {}
        for tray in ("A", "B"):
            detergent, dosage = f"detergent{tray}neutral", f"dosage{tray}"
            if self.hh_supports(1, 12):
                (kinds, read), (amounts, _) = [await self._setting(f"{name}_{tray}") for name in ("DETERGENT", "DOSAGE")]
                product, amount, limits = OPTIDOS.get(str(kinds.get("set"))), amounts.get("set"), [amounts.get("min"), amounts.get("max")]
            else:
                product, read = (await self.optional("hh", "getCommand", detergent)).get("value"), next(READS)
                raw = await self.optional("hh", "getCommand", dosage)
                amount, limits = raw.get("value"), raw.get("minMax")
            if product is not None:
                found[f"optidos-{detergent}"] = Option(f"optidos-{detergent}", detergent, "selection", f"OptiDos {tray}", str(product), options=list(OPTIDOS.values()), read=read)
            if amount is not None and (span := _limits(limits)):
                found[f"optidos-{dosage}"] = Option(f"optidos-{dosage}", dosage, "range", f"OptiDos {tray} ml", str(amount), low=span[0], high=span[1])
        return found

    async def write(self, option: Option, value: str) -> str | None:
        """Eine Einstellung ändern. Gibt den Wert zurück, den das Gerät danach meldet."""
        await self.command("hh", f"set{option.command}", value, attempts=2, kind=None)
        if option.key.startswith("optidos-"):
            return value
        # Das Gerät meldet kurz noch den alten Wert
        for delay in (0, 0.5):
            await asyncio.sleep(delay * RETRY_DELAY)
            try:
                answer = (await self.command("hh", "getCommand", option.command, attempts=1)).get("value")
            except ApiError:
                return value
            if str(answer) == value:
                break
        return None if answer is None else str(answer)

    async def run(self, option: Option) -> None:
        """Eine Aktion auslösen, etwa einen Zähler löschen."""
        await self.command("hh", f"do{option.command}", attempts=2, kind=None)

    # ----- Programme -----

    async def programs(self) -> dict[int, str]:
        """Wählbare Programme mit dem Namen vom Gerät. Leer bei Geräten mit Zonen (Backofen, Kühlschrank)."""
        current = await self.command("hh", "getProgram", kind=list, attempts=2)
        if any(isinstance(item, dict) and item.get("zone") for item in current):
            return {}
        names: dict[int, str] = {}
        for program in (await self.command("hh", "getAllProgramIds", kind=list))[:MOST]:
            if isinstance(program, list | dict):
                continue
            details = await self.optional("hh", "getProgram", compact({"id": program}), kind=list)
            name = clean(details[0].get("name"))[:LONGEST] if details and isinstance(details[0], dict) else ""
            if name and name not in names.values():
                names[program] = name
        return names

    async def set_program(self, values: dict[str, Any]) -> None:
        # Ältere Geräte nehmen nur einen Wert je Anfrage
        parts = [values] if self.hh_supports(1, 5) else [{key: values[key]} for key in ("id", "duration") if values.get(key)]
        for part in parts:
            await self.command("hh", "setProgram", compact(part), attempts=2, kind=None)

    async def stop_program(self) -> None:
        if self.hh_supports(1, 3):
            await self.command("hh", "setProgram", compact({"status": "idle"}), attempts=2, kind=None)
        else:
            await self.command("hh", "doTurnOff", attempts=2, kind=None)

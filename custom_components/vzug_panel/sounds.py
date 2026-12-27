"""
Töne auf Medienplayern.

Ein Lautsprecher kann sich nicht anmelden. Darum verlangt die Adresse eine Anmeldung, und er bekommt sie signiert für den Inhaltsbenutzer von
Home Assistant, gültig bis kurz nach dem Ende des Tons. Ohne Signatur gibt es nichts zu holen.

Lehnt ein Medienplayer die Adresse ab, bekommt er denselben Ton wie aus der Mediathek (media_source.py). Jene Adresse signiert Home Assistant
selbst, in der Regel für einen Tag: für hochgeladene Töne wäre das zu lang.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from pathlib import Path
import time
from typing import Any

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .calls import async_bounded_call, note_problem
from .const import DOMAIN, SERVICE_TIMEOUT

_LOGGER = logging.getLogger(__name__)
# Eigener Name, damit Tests nur diese Pausen verkürzen
_sleep = asyncio.sleep

# Name -> Länge in Sekunden (docs/brand/make_sounds.py, geprüft in tests/test_sounds.py)
SOUNDS = {"bell": 2.4, "chime": 2.4, "marimba": 2.0, "pip": 1.2}
URL = "/api/vzug_panel/sound"
MIME = "audio/mpeg"
SIGNED_MARGIN = 120
# So lange auf die Lautstärke eines eben eingeschalteten Medienplayers warten: 30 × 0,1 s
WAKE_TRIES, WAKE_PAUSE = 30, 0.1
# So lange kann der Zustand nach dem Zurückstellen noch den Ton zeigen (manche werden nur alle 10 s abgefragt)
STALE = 30


def sound_file(name: str, repeat: str) -> Path | None:
    """Feste Listen: weder Name noch Zahl erreichen das Dateisystem ungeprüft. Wiederholungen stehen in einer Datei, sonst klänge es abgehackt."""
    return Path(__file__).parent / "sounds" / f"{name}-{repeat}.mp3" if name in SOUNDS and repeat in ("1", "2", "3", "4", "5") else None


class SoundView(HomeAssistantView):
    url = URL + "/{repeat}/{name}.mp3"
    name = "api:vzug_panel:sound"
    requires_auth = True

    async def get(self, request: web.Request, repeat: str, name: str) -> web.FileResponse:
        if (path := sound_file(name, repeat)) is None:
            raise web.HTTPNotFound
        return web.FileResponse(path, headers={"Cache-Control": "no-store", "Content-Type": MIME})


def _base_url(hass: HomeAssistant) -> str | None:
    try:
        return get_url(hass, allow_external=False, prefer_external=False)
    except NoURLAvailableError:
        try:
            return get_url(hass)
        except NoURLAvailableError:
            _LOGGER.error("No Home Assistant URL for the tone; set it under Settings > System > Network")
            return None


@dataclass(frozen=True, slots=True)
class Before:
    """Stand eines Medienplayers vor dem Ton. None heisst: er nennt ihn nicht."""

    volume: float | None
    muted: bool | None
    off: bool


class Speakers:
    """Spielt einen Ton in der gewählten Lautstärke und stellt danach immer alles zurück, auch nach einem Fehler oder Abbruch."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        # Ein Ton nach dem anderen: endeten zwei Maschinen zugleich, merkte sich der zweite sonst die Lautstärke des ersten Tons
        self._lock = asyncio.Lock()
        self._last: dict[str, tuple[float, float, Before]] = {}
        """Zuletzt zurückgestellt: Zeit, Lautstärke des Tons, eigentlicher Stand"""
        self._by_source: set[str] = set()
        """Medienplayer, die die Adresse abgelehnt und den Ton als Medienquelle gespielt haben"""

    async def async_play(self, step: dict[str, Any]) -> bool:
        async with self._lock:
            return await self._play(step)

    async def _call(self, domain: str, service: str, data: dict[str, Any]) -> bool:
        return await async_bounded_call(self.hass, domain, service, data)

    async def _start(self, player: str, address: str, source: str, length: float) -> bool:
        """Zuerst mit der Adresse, die jeder versteht. Lehnt er sie ab, wie aus der Mediathek; das merkt er sich bis zum Neustart."""
        # AirPlay antwortet erst nach dem Ton
        limit = SERVICE_TIMEOUT + length
        ways = [address, source] if "media_source" in self.hass.config.components else [address]
        if player in self._by_source:
            ways.reverse()
        for way in ways:
            began = time.monotonic()
            if await async_bounded_call(self.hass, "media_player", "play_media", {"entity_id": player, "media_content_id": way, "media_content_type": "music"}, limit, about=player):
                (self._by_source.add if way == source else self._by_source.discard)(player)
                return True
            if time.monotonic() - began >= limit:
                break  # Keine Antwort: der erste Versuch läuft vielleicht noch
        return False

    async def _before(self, player: str, woken: list[str]) -> Before:
        state = self.hass.states.get(player)
        assert state is not None
        off = state.state == "off"
        if off and state.attributes.get("volume_level") is None and state.attributes.get("supported_features", 0) & MediaPlayerEntityFeature.TURN_ON:
            # Ausgeschaltet nennt er seine Lautstärke nicht. Ohne sie bliebe er nach dem Ton laut
            woken.append(player)
            await self._call("media_player", "turn_on", {"entity_id": player})
            for _ in range(WAKE_TRIES):
                state = self.hass.states.get(player) or state
                if state.attributes.get("volume_level") is not None:
                    break
                await _sleep(WAKE_PAUSE)
        volume, muted = state.attributes.get("volume_level"), state.attributes.get("is_volume_muted")
        if (last := self._last.get(player)) and time.monotonic() - last[0] < STALE and volume is not None and abs(volume - last[1]) < 0.01:
            # Der Zustand in Home Assistant hinkt nach und zeigt noch den vorigen Ton
            volume, muted = last[2].volume, last[2].muted
        return Before(volume, muted, off)

    async def _play(self, step: dict[str, Any]) -> bool:
        players = [p for p in step["players"] if (s := self.hass.states.get(p)) is not None and s.state != "unavailable"]
        base = _base_url(self.hass)
        if not players or base is None:
            if not players:
                _LOGGER.warning("The tone was skipped: none of its media players is available")
            note_problem("test_no_url" if players else "test_no_player")
            return False
        length = SOUNDS[step["sound"]] * step["repeat"]
        path = async_sign_path(self.hass, f"{URL}/{step['repeat']}/{step['sound']}.mp3", timedelta(seconds=length + SIGNED_MARGIN), use_content_user=True)
        source = f"media-source://{DOMAIN}/{step['repeat']}/{step['sound']}"
        level = step["volume"] / 100
        registry, woken = er.async_get(self.hass), []
        # Sonos kann auch die laufende Musik und die Gruppe festhalten
        whole = [p for p in players if (e := registry.async_get(p)) and e.platform == "sonos"] if self.hass.services.has_service("sonos", "snapshot") else []
        try:
            before = dict(zip(players, await asyncio.gather(*(self._before(p, woken) for p in players)), strict=True))
            if whole:
                await self._call("sonos", "snapshot", {"entity_id": whole, "with_group": True})
        except asyncio.CancelledError:
            # Noch spielt nichts: nur wieder ausschalten, was zum Lesen der Lautstärke eingeschaltet wurde
            if off := [p for p in woken if (s := self.hass.states.get(p)) and s.attributes.get("supported_features", 0) & MediaPlayerEntityFeature.TURN_OFF]:
                await asyncio.shield(self.hass.async_create_background_task(self._call("media_player", "turn_off", {"entity_id": off}), "vzug_panel restore speakers"))
            raise
        try:
            await self._call("media_player", "volume_set", {"entity_id": players, "volume_level": level})
            if muted := [p for p in players if before[p].muted]:
                await self._call("media_player", "volume_mute", {"entity_id": muted, "is_volume_muted": False})
            # Jeder für sich: lehnt einer ab, spielen die anderen trotzdem zu Ende
            played = await asyncio.gather(*(self._start(p, base + path, source, length) for p in players))
            for player, fine in zip(players, played, strict=True):
                if not fine:
                    note_problem("test_player", state.name if (state := self.hass.states.get(player)) else player)
            ok = any(played)
            if ok:
                await _sleep(length + 0.5)
            return ok
        finally:
            # Auch nach Abbruch oder Fehler zurückstellen; als eigene Aufgabe, damit ein Abbruch das Zurückstellen nicht mit abbricht
            task = self.hass.async_create_background_task(self._restore(before, whole, level), "vzug_panel restore speakers")
            await asyncio.shield(task)

    async def _restore(self, before: dict[str, Before], whole: list[str], level: float) -> None:
        await self._call("media_player", "media_stop", {"entity_id": list(before)})
        if whole:
            # In einem Aufruf: eine Gruppe wird gemeinsam zurückgestellt, ein zweiter fände keine Aufnahme mehr
            await self._call("sonos", "restore", {"entity_id": whole, "with_group": True})
        # Die Lautstärke auch bei Sonos selbst: misslingt dort das Zurückstellen, meldet der Dienst keinen Fehler
        await asyncio.gather(*(self._restore_one(player, state, level) for player, state in before.items()))

    async def _restore_one(self, player: str, before: Before, level: float) -> None:
        if before.volume is not None:
            await self._call("media_player", "volume_set", {"entity_id": player, "volume_level": before.volume})
        if before.muted is not None:
            await self._call("media_player", "volume_mute", {"entity_id": player, "is_volume_muted": before.muted})
        self._last[player] = (time.monotonic(), level, before)
        state = self.hass.states.get(player)
        if before.off and state and state.attributes.get("supported_features", 0) & MediaPlayerEntityFeature.TURN_OFF:
            await self._call("media_player", "turn_off", {"entity_id": player})

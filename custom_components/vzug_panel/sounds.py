"""
Töne auf Medienplayern.

Ein Lautsprecher kann sich nicht anmelden. Darum verlangt die Adresse eine Anmeldung, und er bekommt sie signiert für den Inhaltsbenutzer von
Home Assistant, gültig bis kurz nach dem Ende des Tons. Ohne Signatur gibt es nichts zu holen.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import io
import logging
from pathlib import Path
from typing import Any
import wave

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .calls import async_bounded_call

_LOGGER = logging.getLogger(__name__)
# Eigener Name, damit Tests nur diese Pausen verkürzen
_sleep = asyncio.sleep

# Name -> Länge in Sekunden (docs/brand/make_sounds.py, geprüft in tests/test_sounds.py)
SOUNDS = {"bell": 2.4, "chime": 2.4, "marimba": 2.0, "pip": 1.2}
URL = "/api/vzug_panel/sound"
SIGNED_MARGIN = 120


def _render(name: str, repeat: int) -> bytes:
    """Wiederholungen in einer Datei: ein neu gestarteter Lautsprecher klänge abgehackt."""
    with wave.open(str(Path(__file__).parent / "sounds" / f"{name}.wav"), "rb") as source:
        params, frames = source.getparams(), source.readframes(source.getnframes())
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        target.setparams(params)
        target.writeframes(frames * repeat)
    return out.getvalue()


class SoundView(HomeAssistantView):
    url = URL + "/{repeat}/{name}.wav"
    name = "api:vzug_panel:sound"
    requires_auth = True

    async def get(self, request: web.Request, repeat: str, name: str) -> web.Response:
        # Feste Listen: weder Name noch Zahl erreichen das Dateisystem ungeprüft
        if name not in SOUNDS or repeat not in ("1", "2", "3", "4", "5"):
            raise web.HTTPNotFound
        body = await request.app["hass"].async_add_executor_job(_render, name, int(repeat))
        return web.Response(body=body, content_type="audio/wav", headers={"Cache-Control": "no-store"})


def _base_url(hass: HomeAssistant) -> str | None:
    try:
        return get_url(hass, allow_external=False, prefer_external=False)
    except NoURLAvailableError:
        try:
            return get_url(hass)
        except NoURLAvailableError:
            _LOGGER.error("No Home Assistant URL for the tone; set it under Settings > System > Network")
            return None


class Speakers:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        # Ein Ton nach dem anderen: endeten zwei Maschinen zugleich, merkte sich der zweite sonst die Lautstärke des ersten Tons
        self._lock = asyncio.Lock()

    async def async_play(self, step: dict[str, Any]) -> bool:
        async with self._lock:
            return await self._play(step)

    async def _call(self, domain: str, service: str, data: dict[str, Any]) -> bool:
        return await async_bounded_call(self.hass, domain, service, data)

    async def _play(self, step: dict[str, Any]) -> bool:
        players = [p for p in step["players"] if (s := self.hass.states.get(p)) is not None and s.state != "unavailable"]
        base = _base_url(self.hass)
        if not players or base is None:
            if not players:
                _LOGGER.warning("The tone was skipped: none of its media players is available")
            return False
        length = SOUNDS[step["sound"]] * step["repeat"]
        path = async_sign_path(self.hass, f"{URL}/{step['repeat']}/{step['sound']}.wav", timedelta(seconds=length + SIGNED_MARGIN), use_content_user=True)
        before = {p: self.hass.states.get(p) for p in players}
        registry = er.async_get(self.hass)
        whole = [p for p in players if (e := registry.async_get(p)) and e.platform == "sonos"] if self.hass.services.has_service("sonos", "snapshot") else []
        if whole:
            await self._call("sonos", "snapshot", {"entity_id": whole, "with_group": True})
        try:
            await self._call("media_player", "volume_set", {"entity_id": players, "volume_level": step["volume"] / 100})
            ok = await self._call("media_player", "play_media", {"entity_id": players, "media_content_id": base + path, "media_content_type": "music"})
            if ok:
                await _sleep(length + 0.5)
            return ok
        finally:
            # Auch nach Abbruch oder Fehler zurückstellen; als eigene Aufgabe, damit ein Abbruch das Zurückstellen nicht mit abbricht
            task = self.hass.async_create_background_task(self._restore(before, whole), "vzug_panel restore speakers")
            await asyncio.shield(task)

    async def _restore(self, before: dict[str, Any], whole: list[str]) -> None:
        await self._call("media_player", "media_stop", {"entity_id": list(before)})
        for player, state in before.items():
            if player in whole:
                await self._call("sonos", "restore", {"entity_id": player, "with_group": True})
                continue
            for key, service, field in (("volume_level", "volume_set", "volume_level"), ("is_volume_muted", "volume_mute", "is_volume_muted")):
                if state.attributes.get(key) is not None:
                    await self._call("media_player", service, {"entity_id": player, field: state.attributes[key]})
            if state.state == "off" and state.attributes.get("supported_features", 0) & MediaPlayerEntityFeature.TURN_OFF:
                await self._call("media_player", "turn_off", {"entity_id": player})

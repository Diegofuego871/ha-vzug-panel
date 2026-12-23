"""Töne: Adresse nur mit Anmeldung oder Signatur, Lautsprecher danach wie vorher."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import wave

import pytest
from homeassistant.core import HomeAssistant

from custom_components.vzug_panel.const import DATA_MANAGER
from custom_components.vzug_panel.sounds import SIGNED_MARGIN, SOUNDS

from .common import record

STEP = {"type": "sound", "players": ["media_player.kueche"], "sound": "bell", "volume": 35, "repeat": 2}


def test_lengths_match_the_files() -> None:
    folder = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel" / "sounds"
    assert {file.stem for file in folder.glob("*.wav")} == set(SOUNDS)
    for name, length in SOUNDS.items():
        with wave.open(str(folder / f"{name}.wav")) as file:
            assert file.getnframes() / file.getframerate() == pytest.approx(length, abs=0.01)


async def _play(hass: HomeAssistant, monkeypatch, state: str = "idle", step: dict = STEP) -> tuple[bool, dict[str, list]]:
    await hass.config.async_update(internal_url="http://192.0.2.1:8123")
    hass.states.async_set("media_player.kueche", state, {"volume_level": 0.2, "is_volume_muted": False, "supported_features": 256})
    calls = {name: record(hass, "media_player", name) for name in ("volume_set", "play_media", "media_stop", "volume_mute", "turn_off")}

    async def sleep(seconds: float) -> None:
        assert seconds == pytest.approx(5.3)

    monkeypatch.setattr("custom_components.vzug_panel.sounds._sleep", sleep)
    return await hass.data[DATA_MANAGER].routines.speakers.async_play(step), calls


async def test_play_and_restore(hass: HomeAssistant, entry, monkeypatch, hass_client_no_auth, freezer) -> None:
    ok, calls = await _play(hass, monkeypatch, "off")
    assert ok and [call["volume_level"] for call in calls["volume_set"]] == [0.35, 0.2]
    assert len(calls["media_stop"]) == len(calls["volume_mute"]) == len(calls["turn_off"]) == 1

    # Der Lautsprecher holt den Ton ohne Anmeldung, aber nur mit der Signatur und nur kurz
    path = calls["play_media"][0]["media_content_id"].removeprefix("http://192.0.2.1:8123")
    client = await hass_client_no_auth()
    response = await client.get(path)
    assert response.status == 200 and (await response.read())[:4] == b"RIFF"
    assert (await client.get(path.partition("?")[0])).status == 401
    assert (await client.get(path.replace("bell", "pip"))).status == 401
    freezer.tick(timedelta(seconds=SIGNED_MARGIN + 60))
    assert (await client.get(path)).status == 401


async def test_unavailable_player_is_skipped(hass: HomeAssistant, entry, monkeypatch) -> None:
    ok, calls = await _play(hass, monkeypatch, "unavailable")
    assert not ok and not calls["play_media"]


@pytest.mark.parametrize("path", ["9/bell", "²/bell", "1/geheim", "1/..%2Fconst"])
async def test_only_known_sounds(hass: HomeAssistant, entry, hass_client, path: str) -> None:
    client = await hass_client()
    assert (await client.get(f"/api/vzug_panel/sound/{path}.wav")).status in (400, 404)

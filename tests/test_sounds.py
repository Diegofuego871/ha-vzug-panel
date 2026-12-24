"""Töne: Adresse nur mit Anmeldung oder Signatur, Lautsprecher danach wie vorher."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import wave

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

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


class Speaker:
    """Lautsprecher, der auf die Dienste reagiert wie ein echter: ausgeschaltet nennt er keine Lautstärke, der Zustand kommt auf Wunsch verspätet."""

    def __init__(self, hass: HomeAssistant, monkeypatch, name: str = "kueche", *, volume: float = 0.2, muted: bool = False, on: bool = True) -> None:
        self.hass, self.entity_id = hass, f"media_player.{name}"
        self.volume, self.muted, self.on, self.late = volume, muted, on, False
        self.heard: list[tuple[float, bool]] = []
        self.calls: list[str] = []
        for service in ("volume_set", "volume_mute", "play_media", "media_stop", "turn_on", "turn_off"):
            hass.services.async_register("media_player", service, self._handle)

        async def sleep(_seconds: float) -> None:
            return

        monkeypatch.setattr("custom_components.vzug_panel.sounds._sleep", sleep)
        self.show()

    def show(self) -> None:
        shown = {"volume_level": self.volume, "is_volume_muted": self.muted} if self.on else {}
        self.hass.states.async_set(self.entity_id, "idle" if self.on else "off", {**shown, "supported_features": 128 | 256})

    async def _handle(self, call) -> None:
        self.calls.append(call.service)
        if call.service == "volume_set":
            self.volume = call.data["volume_level"]
        elif call.service == "volume_mute":
            self.muted = call.data["is_volume_muted"]
        elif call.service == "play_media":
            self.on = True
            self.heard.append((self.volume, self.muted))
        elif call.service.startswith("turn_"):
            self.on = call.service == "turn_on"
        if not self.late:
            self.show()


@pytest.fixture
async def speakers(hass: HomeAssistant, entry):
    await hass.config.async_update(internal_url="http://192.0.2.1:8123")
    return hass.data[DATA_MANAGER].routines.speakers


async def test_muted_speaker_is_heard_and_muted_again(hass: HomeAssistant, speakers, monkeypatch) -> None:
    speaker = Speaker(hass, monkeypatch, muted=True)
    assert await speakers.async_play(STEP)
    assert speaker.heard == [(0.35, False)] and (speaker.volume, speaker.muted) == (0.2, True)


async def test_volume_of_a_switched_off_speaker(hass: HomeAssistant, speakers, monkeypatch) -> None:
    speaker = Speaker(hass, monkeypatch, on=False)
    assert await speakers.async_play(STEP)
    assert speaker.heard == [(0.35, False)] and (speaker.volume, speaker.on) == (0.2, False)


async def test_two_tones_in_a_row(hass: HomeAssistant, speakers, monkeypatch) -> None:
    """Der Zustand hinkt nach: der zweite Ton darf die Lautstärke des ersten nicht für die eigentliche halten."""
    speaker = Speaker(hass, monkeypatch)
    real = speakers._restore

    async def restore(*args) -> None:
        speaker.late = True
        await real(*args)

    monkeypatch.setattr(speakers, "_restore", restore)
    await speakers.async_play(STEP)
    assert hass.states.get(speaker.entity_id).attributes["volume_level"] == 0.35
    await speakers.async_play({**STEP, "volume": 60})
    assert speaker.volume == 0.2


@pytest.mark.parametrize("broken", [False, True])
async def test_sonos(hass: HomeAssistant, speakers, monkeypatch, broken: bool) -> None:
    """Musik und Gruppe stellt Sonos selbst zurück. Misslingt das, kommt wenigstens die Lautstärke zurück."""
    registry = er.async_get(hass)
    for name in ("kueche", "bad"):
        registry.async_get_or_create("media_player", "sonos", name, suggested_object_id=name)
    speaker = Speaker(hass, monkeypatch)
    hass.states.async_set("media_player.bad", "idle", {"volume_level": 0.2, "is_volume_muted": False})
    calls = {}

    async def handle(call) -> None:
        calls.setdefault(call.service, []).append(sorted(call.data["entity_id"]))
        if broken:
            raise ValueError
        if call.service == "restore":
            speaker.volume = 0.2

    for service in ("snapshot", "restore"):
        hass.services.async_register("sonos", service, handle)
    both = ["media_player.bad", "media_player.kueche"]
    assert await speakers.async_play({**STEP, "players": both})
    # Beide zusammen: stehen sie in einer Gruppe, gilt die Aufnahme nur für einen Aufruf
    assert calls == {"snapshot": [both], "restore": [both]} and speaker.volume == 0.2


async def test_one_broken_player_does_not_silence_the_others(hass: HomeAssistant, entry, monkeypatch, caplog: pytest.LogCaptureFixture) -> None:
    """Der Ton läuft auf den übrigen zu Ende; das Protokoll nennt Medienplayer und Grund, aber keine Adresse."""
    slept: list[float] = []
    await hass.config.async_update(internal_url="http://192.0.2.1:8123")
    for name in ("kueche", "bad"):
        hass.states.async_set(f"media_player.{name}", "idle", {"volume_level": 0.2})
    for name in ("volume_set", "media_stop", "volume_mute"):
        record(hass, "media_player", name)
    played: list[str] = []

    async def play(call: ServiceCall) -> None:
        players = [call.data["entity_id"]] if isinstance(call.data["entity_id"], str) else call.data["entity_id"]
        played.extend(set(players) - {"media_player.bad"})
        if "media_player.bad" in players:
            raise HomeAssistantError(f"No playable items found for {call.data['media_content_id']} at 192.0.2.77")

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    hass.services.async_register("media_player", "play_media", play)
    monkeypatch.setattr("custom_components.vzug_panel.sounds._sleep", sleep)
    assert await hass.data[DATA_MANAGER].routines.speakers.async_play({**STEP, "players": ["media_player.bad", "media_player.kueche"]})
    assert played == ["media_player.kueche"] and slept == [pytest.approx(5.3)]
    assert "media_player.bad" in caplog.text and "No playable items found" in caplog.text
    assert not any(secret in caplog.text for secret in ("authSig", "192.0.2.", "/api/vzug_panel"))

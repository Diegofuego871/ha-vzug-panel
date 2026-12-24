"""Töne: Adresse nur mit Anmeldung oder Signatur, Lautsprecher danach wie vorher."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.components import media_source
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.vzug_panel.const import DATA_MANAGER, SERVICE_TIMEOUT
from custom_components.vzug_panel.sounds import SIGNED_MARGIN, SOUNDS

from .common import record

STEP = {"type": "sound", "players": ["media_player.kueche"], "sound": "bell", "volume": 35, "repeat": 2}


def _mp3(data: bytes) -> float:
    """Länge in Sekunden aus den Rahmen: MPEG 2, Layer III, 22,05 kHz, einkanalig"""
    rates, at, frames = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160), 0, 0
    while at < len(data):
        assert data[at] == 0xFF and data[at + 1] & 0xFE == 0xF2 and data[at + 2] >> 2 & 3 == 0 and data[at + 3] >> 6 == 3
        at += 72000 * rates[data[at + 2] >> 4] // 22050 + (data[at + 2] >> 1 & 1)
        frames += 1
    return frames * 576 / 22050


def test_files() -> None:
    """Je Ton und Anzahl eine Datei. Über 56 KB verklemmt sich pyatv (AirPlay) am eigenen Puffer: 10 s Stille oder ein Fehler."""
    folder = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel" / "sounds"
    assert {file.name for file in folder.iterdir()} == {f"{name}-{repeat}.mp3" for name in SOUNDS for repeat in range(1, 6)}
    for name, length in SOUNDS.items():
        for repeat in range(1, 6):
            data = (folder / f"{name}-{repeat}.mp3").read_bytes()
            assert len(data) < 52000 and _mp3(data) == pytest.approx(length * repeat, abs=0.12)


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
    assert response.status == 200 and _mp3(await response.read()) == pytest.approx(4.8, abs=0.12)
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
    assert (await client.get(f"/api/vzug_panel/sound/{path}.mp3")).status in (400, 404)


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


async def test_player_that_refuses_the_address(hass: HomeAssistant, speakers, monkeypatch, hass_client_no_auth) -> None:
    """Er bekommt den Ton wie aus der Mediathek, beim nächsten Mal gleich so."""
    assert await async_setup_component(hass, "media_source", {})
    Speaker(hass, monkeypatch)
    asked: list[str] = []

    async def play(call: ServiceCall) -> None:
        asked.append(call.data["media_content_id"])
        if not media_source.is_media_source_id(asked[-1]):
            raise HomeAssistantError("failed to init decoder")

    hass.services.async_register("media_player", "play_media", play)
    assert await speakers.async_play(STEP) and await speakers.async_play(STEP)
    assert [address.partition(":")[0] for address in asked] == ["http", "media-source", "media-source"]
    media = await media_source.async_resolve_media(hass, asked[1], "media_player.kueche")
    assert media.mime_type == "audio/mpeg" and media.path.name == "bell-2.mp3" and media.path.is_file()
    # Auch dieser Weg braucht eine Anmeldung oder Signatur
    assert (await (await hass_client_no_auth()).get(media.url)).status == 401


async def test_media_source_knows_only_the_tones(hass: HomeAssistant, entry) -> None:
    assert await async_setup_component(hass, "media_source", {})
    tones = (await media_source.async_browse_media(hass, "media-source://vzug_panel")).children
    assert len(tones) == len(SOUNDS)
    for tone in tones:
        assert (await media_source.async_resolve_media(hass, tone.media_content_id, None)).path.is_file()
    for bad in ("", "/1", "/9/bell", "/1/geheim", "/1/../../const", "/²/bell"):
        with pytest.raises(media_source.Unresolvable):
            await media_source.async_resolve_media(hass, f"media-source://vzug_panel{bad}", None)


async def test_player_that_answers_only_after_the_tone(hass: HomeAssistant, speakers, monkeypatch) -> None:
    """AirPlay antwortet erst, wenn der Ton zu Ende ist: so lange muss die Frist reichen."""
    Speaker(hass, monkeypatch)
    limits: list[float | None] = []

    async def call(_hass, _domain, service, _data, timeout=None, about="") -> bool:
        if service == "play_media":
            limits.append(timeout)
        return True

    monkeypatch.setattr("custom_components.vzug_panel.sounds.async_bounded_call", call)
    assert await speakers.async_play({**STEP, "repeat": 5})
    assert limits == [pytest.approx(SERVICE_TIMEOUT + 12)]

"""Gemeinsame Fixtures: echtes Home Assistant über pytest-homeassistant."""

from __future__ import annotations

import httpx2
import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vzug_panel import api
from custom_components.vzug_panel.const import DOMAIN

from .common import NETWORK, respond


@pytest.fixture(autouse=True)
def custom_integration(request: pytest.FixtureRequest) -> None:
    """Lädt custom_components in jedem Test mit Home Assistant; das Frontend-Paket fehlt im Test und gilt als geladen."""
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")
        hass = request.getfixturevalue("hass")
        hass.config.components.add("frontend")
        hass.data[DATA_EXTRA_MODULE_URL] = set()


@pytest.fixture(autouse=True)
def no_deprecated_home_assistant_use(caplog: pytest.LogCaptureFixture):
    """Veraltete Schnittstellen meldet Home Assistant nur im Log; hier werden sie zum Fehler."""
    yield
    hits = [
        record.getMessage()
        for when in ("setup", "call", "teardown")
        for record in caplog.get_records(when)
        if f"custom integration '{DOMAIN}'" in record.getMessage() and "Detected" in record.getMessage()
    ]
    assert not hits, hits[0]


@pytest.fixture(autouse=True)
def home_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Der echte Client spricht mit nachgestellten Geräten; Pausen zwischen Versuchen entfallen."""
    NETWORK.clear()

    def create(self: api.Client) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(auth=self._auth, transport=httpx2.MockTransport(respond))

    monkeypatch.setattr(api.Client, "_create", create)
    monkeypatch.setattr(api, "RETRY_DELAY", 0)


@pytest.fixture(autouse=True)
async def unload(request: pytest.FixtureRequest):
    """Am Ende wie beim Beenden entladen: so fiele auch ein Zeitgeber auf, der das Entladen überlebt."""
    hass = request.getfixturevalue("hass") if "hass" in request.fixturenames else None
    yield
    for item in hass.config_entries.async_entries(DOMAIN) if hass else ():
        if item.state is ConfigEntryState.LOADED:
            assert await hass.config_entries.async_unload(item.entry_id)


@pytest.fixture
def setup(hass: HomeAssistant):
    """Erst einrichten, wenn der Test seine Geräte angelegt hat. Ohne Gerät bleibt ein Eintrag wie aus 0.2: nur das Panel."""

    async def run() -> MockConfigEntry:
        if not hass.config_entries.async_entries(DOMAIN):
            MockConfigEntry(domain=DOMAIN, title="V-ZUG Panel").add_to_hass(hass)
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
        return hass.config_entries.async_entries(DOMAIN)[0]

    return run


@pytest.fixture
async def entry(hass: HomeAssistant, setup) -> MockConfigEntry:
    return await setup()

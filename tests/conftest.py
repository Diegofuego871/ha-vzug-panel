"""Gemeinsame Fixtures: echtes Home Assistant über pytest-homeassistant."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vzug_panel.const import DOMAIN


@pytest.fixture(autouse=True)
def custom_integration(request: pytest.FixtureRequest) -> None:
    """Lädt custom_components in jedem Test mit Home Assistant; das Frontend-Paket fehlt im Test und gilt als geladen."""
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")
        request.getfixturevalue("hass").config.components.add("frontend")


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


@pytest.fixture
def pending_entry(hass: HomeAssistant) -> MockConfigEntry:
    item = MockConfigEntry(domain=DOMAIN, title="V-ZUG Panel")
    item.add_to_hass(hass)
    return item


@pytest.fixture
def setup(hass: HomeAssistant, pending_entry: MockConfigEntry):
    """Erst einrichten, wenn der Test seine Geräte angelegt hat."""

    async def run() -> MockConfigEntry:
        assert await hass.config_entries.async_setup(pending_entry.entry_id)
        await hass.async_block_till_done()
        return pending_entry

    return run


@pytest.fixture
async def entry(hass: HomeAssistant, setup, pending_entry: MockConfigEntry) -> MockConfigEntry:
    if pending_entry.state is ConfigEntryState.NOT_LOADED:
        await setup()
    return pending_entry

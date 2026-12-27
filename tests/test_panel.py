"""Registrierung des Panels und Auslieferung seiner Dateien."""

from __future__ import annotations

from pathlib import Path
import re

from aiohttp import web
import pytest
import voluptuous as vol
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS
from homeassistant.core import HomeAssistant
from yarl import URL

from custom_components.vzug_panel.const import PANEL_ELEMENT, PANEL_STATIC_URL_PATH, PANEL_URL_PATH, PANEL_VERSION
from custom_components.vzug_panel.panel import PanelFilesView, _panel_files
from custom_components.vzug_panel.settings import DEVICE

PANEL = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel" / "panel"


async def test_register_unload_and_reload(hass: HomeAssistant, entry) -> None:
    panel = hass.data[DATA_PANELS][PANEL_URL_PATH]
    custom = panel.config["_panel_custom"]
    card = f"{PANEL_STATIC_URL_PATH}/card.js?v={PANEL_VERSION}"
    # Jeder darf hinein; was er dort darf, prüft test_security.py
    assert panel.require_admin is False
    assert custom["name"] == PANEL_ELEMENT and custom["embed_iframe"] is True
    assert custom["module_url"] == f"{PANEL_STATIC_URL_PATH}/entry.js?v={PANEL_VERSION}"

    # Die Karte lädt Home Assistant in seiner Oberfläche für jeden Benutzer
    assert hass.data[DATA_EXTRA_MODULE_URL] == {card}

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS] and not hass.data[DATA_EXTRA_MODULE_URL]
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert PANEL_URL_PATH in hass.data[DATA_PANELS] and hass.data[DATA_EXTRA_MODULE_URL] == {card}


async def test_files_without_login(hass: HomeAssistant, entry, hass_client_no_auth) -> None:
    client = await hass_client_no_auth()
    for file in PANEL.glob("*.js"):
        response = await client.get(f"{PANEL_STATIC_URL_PATH}/{file.name}")
        assert response.status == 200, file.name
        assert response.headers["Cache-Control"] == "no-cache"
        assert "javascript" in response.headers["Content-Type"]


@pytest.mark.parametrize("name", ["missing.js", "const.py", "..%2Fconst.py", "%2e%2e%2fmanifest.json"])
async def test_no_other_files(hass: HomeAssistant, entry, hass_client_no_auth, name: str) -> None:
    client = await hass_client_no_auth()
    # encoded=True: sonst schickte der Test-Client den Pfad schon bereinigt
    response = await client.get(URL(f"{PANEL_STATIC_URL_PATH}/{name}", encoded=True))
    # 400: der Sicherheitsfilter von Home Assistant weist ".." ab, bevor die View ihn sieht
    assert response.status == (400 if "%2F" in name.upper() else 404)
    text = await response.text()
    assert "DOMAIN" not in text and "vzug_panel" not in text


async def test_view_itself_rejects_other_paths(hass: HomeAssistant) -> None:
    """Auch ohne den Filter von Home Assistant: die View kennt nur ihre Liste."""
    view = PanelFilesView(await hass.async_add_executor_job(_panel_files))
    for name in ("../const.py", "../manifest.json", "/etc/passwd", ""):
        with pytest.raises(web.HTTPNotFound):
            await view.get(None, name)


def test_preload_list_is_complete() -> None:
    """Jedes Modul ausser den zwei Dateien des Einstiegs und den zwei der Dashboard-Karte steht in MODULES."""
    listed = re.search(r"MODULES = \[(.*?)\]", (PANEL / "frame.js").read_text(encoding="utf-8"), re.S)
    assert listed
    assert set(re.findall(r'"([\w-]+)"', listed[1])) == {f.stem for f in PANEL.glob("*.js")} - {"entry", "frame", "card", "window"}


def test_every_theme_variable_is_used() -> None:
    """Was frame.js von Home Assistant ins Dokument des Panels überträgt, kommt dort auch vor."""
    listed = re.search(r"THEME_VARS = \[(.*?)\]", (PANEL / "frame.js").read_text(encoding="utf-8"), re.S)
    assert listed
    used = {name for file in PANEL.glob("*.js") for name in re.findall(r"var\((--[\w-]+)", file.read_text(encoding="utf-8"))}
    assert not set(re.findall(r'"(--[\w-]+)"', listed[1])) - used


def test_live_choices_same_in_panel() -> None:
    """Zur Wahl steht für die Live-Aktivität genau, was der Server annimmt."""
    listed = re.search(r"PLACES = \{(.*?)\};", (PANEL / "live.js").read_text(encoding="utf-8"))
    assert listed
    for place, values in re.findall(r"(\w+): \[(.*?)\]", listed[1]):
        for value in (names := re.findall(r'"(\w+)"', values)):
            assert DEVICE({f"live_{place}": value})[f"live_{place}"] == value
        assert DEVICE({})[f"live_{place}"] == names[0]
        with pytest.raises(vol.Invalid):
            DEVICE({f"live_{place}": "erfunden"})


def test_as_many_sensors_as_the_server_takes() -> None:
    most = int(re.search(r"MOST = (\d+)", (PANEL / "sensors.js").read_text(encoding="utf-8"))[1])
    entities = [f"binary_sensor.melder_{i}" for i in range(most + 1)]
    assert len(DEVICE({"unloaded_by": entities[1:]})["unloaded_by"]) == most
    with pytest.raises(vol.Invalid):
        DEVICE({"unloaded_by": entities})

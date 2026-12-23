"""Konstanten von V-ZUG Panel."""

from __future__ import annotations

DOMAIN = "vzug_panel"

# Domain der Integration, deren Geräte das Panel zeigt (siku2/hass-vzug)
SOURCE_DOMAIN = "vzug"

PANEL_DIR = "panel"
PANEL_ELEMENT = "vzug-panel"
PANEL_ENTRY_FILE = "entry.js"
PANEL_ICON = "mdi:washing-machine"
PANEL_STATIC_URL_PATH = "/vzug_panel_files"
PANEL_TITLE = "V-ZUG"
PANEL_URL_PATH = "vzug-panel"
# Cache-Buster: erhöhen, sobald sich eine Datei unter panel/ ändert
PANEL_VERSION = "1"

DATA_STATIC = f"{DOMAIN}_static"

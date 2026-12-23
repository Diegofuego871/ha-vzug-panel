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
PANEL_VERSION = "2"

DATA_STATIC = f"{DOMAIN}_static"
DATA_MANAGER = f"{DOMAIN}_manager"
DATA_PANELS_OPEN = f"{DOMAIN}_panels_open"

STORE_SETTINGS = f"{DOMAIN}.settings"
STORE_CYCLES = f"{DOMAIN}.cycles"

# Grenze für einen Aufruf (Telefon, Medienplayer): ein totes Gerät hält nie den Rest auf
SERVICE_TIMEOUT = 10
# Älter gemeldete Enden werden nur noch angezeigt, nicht mehr gemeldet
MAX_AGE_MINUTES = 60
# So lange muss "standby" nach einem Lauf bestehen, bis er ohne Meldung der Maschine als fertig gilt
STANDBY_HOLD = 120
# Geht die Maschine mit mehr Restzeit als dieser in den Standby, wurde das Programm abgebrochen
ABORT_MINUTES = 15
REMIND_MAX = 3
LIVE_INTERVAL = 240

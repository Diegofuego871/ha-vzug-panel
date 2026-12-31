"""Konstanten von V-ZUG Panel."""

from __future__ import annotations

DOMAIN = "vzug_panel"

CONF_BASE_URL = "base_url"

# Bis 0.2 stammten die Geräte von einer anderen Integration; daraus werden die Einstellungen übernommen
OLD_DOMAIN = "vzug"

CARD_FILE = "card.js"
PANEL_DIR = "panel"
PANEL_ELEMENT = "vzug-panel"
PANEL_ENTRY_FILE = "entry.js"
PANEL_ICON = "mdi:washing-machine"
PANEL_STATIC_URL_PATH = "/vzug_panel_files"
PANEL_TITLE = "V-ZUG"
PANEL_URL_PATH = "vzug-panel"
# Cache-Buster: erhöhen, sobald sich eine Datei unter panel/ ändert
PANEL_VERSION = "35"

DATA_STATIC = f"{DOMAIN}_static"
DATA_LOCK = f"{DOMAIN}_lock"
DATA_LEFT = f"{DOMAIN}_left"
DATA_MANAGER = f"{DOMAIN}_manager"
DATA_PANELS_OPEN = f"{DOMAIN}_panels_open"

SIGNAL_CHANGED = f"{DOMAIN}_changed"

STORE_SETTINGS = f"{DOMAIN}.settings"
STORE_CYCLES = f"{DOMAIN}.cycles"
STORE_LOG = f"{DOMAIN}.log"
STORE_DEVICES = f"{DOMAIN}.devices"
STORE_RUNS = f"{DOMAIN}.runs"
# So lange bleibt ein Lauf im Protokoll
LOG_DAYS = 365
# Einträge je Gerät: mit 13 Läufen am Tag ein Jahr. Mehr kommt nur von einem defekten Gerät
LOG_MOST = 5000

# Grenze für einen Aufruf (Telefon, Medienplayer): ein totes Gerät hält nie den Rest auf
SERVICE_TIMEOUT = 10
# Älter gemeldete Enden werden nur noch angezeigt, nicht mehr gemeldet
MAX_AGE_MINUTES = 60
# So lange muss "standby" nach einem Lauf bestehen, bis er ohne Meldung der Maschine als fertig gilt
STANDBY_HOLD = 120
# Geht die Maschine mit mehr Restzeit als dieser in den Standby, wurde das Programm abgebrochen
ABORT_MINUTES = 15
# Probelauf der Live-Aktivität in Sekunden: Dauer, Abstand der Schritte, wie lange "Fertig" stehen bleibt
LIVE_TEST, LIVE_TEST_STEP, LIVE_TEST_KEEP = 30, 5, 10
LIVE_INTERVAL = 240
LIVE_PROGRAM = 24  # Zeichen des Programms vor der Restzeit

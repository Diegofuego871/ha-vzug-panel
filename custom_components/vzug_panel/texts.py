"""Texte der Meldungen in der Sprache von Home Assistant (Deutsch, sonst Englisch)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

TEXTS = {
    "en": {
        "done_wash": "The laundry is done.",
        "done_dry": "The laundry is dry.",
        "done_dish": "The dishes are clean.",
        "done_other": "Finished.",
        "soon": "Finished in {minutes} min.",
        "crease": "Crease protection is about to end. Please take out the laundry.",
        "start": "Started.",
        "remind": "Still waiting to be unloaded.",
        "ack": "Unloaded",
        "later": "Remind me later",
        "left": "{name}: {duration} left ({time})",
        "left_plain": "{name}: still running",
        "minutes": "{m} min",
        "hours": "{h}:{m:02} h",
        "clock": "{time}",
        "live_run": "Done at {time}",
        "live_left": "{duration} left",
        "live_end": "~{time}",
        "live_run_plain": "Running",
        "live_done": "Ready to unload",
        "test_program": "Test",
        "sound_bell": "Bell",
        "sound_chime": "Chime",
        "sound_marimba": "Marimba",
        "sound_pip": "Pip",
        "test": "Test: this is what the message looks like.",
    },
    "de": {
        "done_wash": "Die Wäsche ist fertig.",
        "done_dry": "Die Wäsche ist trocken.",
        "done_dish": "Das Geschirr ist sauber.",
        "done_other": "Fertig.",
        "soon": "In {minutes} Min. fertig.",
        "crease": "Der Knitterschutz endet gleich. Bitte Wäsche entnehmen.",
        "start": "Gestartet.",
        "remind": "Wartet noch aufs Ausräumen.",
        "ack": "Ausgeräumt",
        "later": "Später erinnern",
        "left": "{name}: noch {duration} ({time})",
        "left_plain": "{name}: läuft noch",
        "minutes": "{m} Min.",
        "hours": "{h}:{m:02} Std.",
        "clock": "{time} Uhr",
        "live_run": "Fertig um {time}",
        "live_left": "noch {duration}",
        "live_end": "ca. {time}",
        "live_run_plain": "Läuft",
        "live_done": "Bereit zum Ausräumen",
        "test_program": "Test",
        "sound_bell": "Glocke",
        "sound_chime": "Klangspiel",
        "sound_marimba": "Marimba",
        "sound_pip": "Pieps",
        "test": "Test: so sieht die Meldung aus.",
    },
}


def text(hass: HomeAssistant, key: str, **values: object) -> str:
    language = "de" if (hass.config.language or "").lower().split("-")[0] == "de" else "en"
    return TEXTS[language][key].format(**values)


def decimal(hass: HomeAssistant, value: str) -> str:
    """Dezimalzeichen: Punkt in der Schweiz und auf Englisch, sonst auf Deutsch Komma."""
    return value.replace(".", ",") if (hass.config.language or "").lower() == "de" and hass.config.country != "CH" else value

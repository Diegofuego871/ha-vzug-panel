"""Inhalt einer Pushmeldung in Routinen: eigener Text und Bausteine. compose() rechnet gleich wie jenes in panel/content.js (Test)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import voluptuous as vol

# sentence ist der Satz, den die Meldung ohne eigenen Inhalt hätte. Dieselben in PIECES in panel/content.js (Test)
PIECES = ("sentence", "name", "program", "duration", "time", "since", "left", "energy", "water", "others")
ALL = "*"
MAX_TEXT = 500
MISSING, VALUE = "\0", "\1"

Piece = str | dict[str, Any]


def _length(content: list[Piece]) -> list[Piece]:
    if sum(len(piece) for piece in content if isinstance(piece, str)) > MAX_TEXT:
        raise vol.Invalid("text too long")
    return content


CONTENT = vol.All(
    [
        vol.Any(
            vol.All(str, vol.Length(min=1, max=MAX_TEXT)),
            vol.Schema({vol.Required("key"): vol.In([piece for piece in PIECES if piece != "others"])}),
            # Andere Geräte: "*" sind alle, auch später hinzugefügte
            vol.Schema({vol.Required("key"): "others", vol.Optional("devices", default=lambda: [ALL]): vol.All([vol.All(str, vol.Length(min=1, max=64))], vol.Length(min=1, max=100))}),
        )
    ],
    vol.Length(max=60),
    _length,
)


def from_message(step: dict[str, Any]) -> dict[str, Any]:
    """Bis 0.10.1 gab es nur einen festen Text: er wird zum Inhalt."""
    message = step.pop("message", "")
    return {**step, "content": [message]} if message and not step["content"] else step


# Was fehlt, fällt weg: mit seinem Komma, den Klammern und dem doppelten Abstand. Der eigene Text daneben bleibt, wie er ist
_RULES = [
    (re.compile(r"\(" + f" *{MISSING} *" + r"\)"), MISSING),
    (re.compile(f"{MISSING}(?: *[,;]? *{MISSING})+"), MISSING),
    (re.compile(f"[,;] *{MISSING} *([,;])"), r"\1"),
    (re.compile(f"{MISSING} *[,;] *"), MISSING),
    (re.compile(f"[,;] *{MISSING} *(?=[.!?]|$)"), MISSING),
    (re.compile(f"([.!?]{VALUE}?) *{MISSING} *" + r"\.(?!\.)"), r"\1"),
    (re.compile(f"^ *{MISSING} *| *{MISSING} *$| *{MISSING} *(?=[.,;:!?)])"), ""),
    (re.compile(f" *{MISSING} *"), " "),
    (re.compile(r"\." + VALUE + r"\.(?!\.)"), "."),
    (re.compile(VALUE), ""),
]


def compose(content: list[Piece], value: Callable[[dict[str, Any]], str | None]) -> str:
    raw = "".join(re.sub(f"[{MISSING}{VALUE}]", "", piece) if isinstance(piece, str) else (f"{found}{VALUE}" if (found := value(piece)) else MISSING) for piece in content)
    lines = []
    for line in raw.split("\n"):
        gone, said = MISSING in line, line
        for pattern, by in _RULES:
            said = pattern.sub(by, said)
        # Eine Zeile, von der nur Satzzeichen übrig bleiben, fällt ganz weg
        if not gone or re.search(r"[^\s.,;:!?]", said):
            lines.append(said.rstrip())
    return "\n".join(lines).strip()

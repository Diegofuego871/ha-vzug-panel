"""Dienstaufrufe mit Zeitlimit: ein totes Gerät oder ein Fehler hält nie den Rest auf."""

from __future__ import annotations

import asyncio
from contextvars import ContextVar
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant

from .const import SERVICE_TIMEOUT

_LOGGER = logging.getLogger(__name__)
# Beim Testen aus dem Panel: warum etwas nicht ankam, als Schlüssel und Aktion. Sonst None
problems: ContextVar[list[tuple[str, str | None]] | None] = ContextVar("vzug_panel_problems", default=None)


# Der Text eines Fehlers kann signierte Adressen enthalten: davon bleibt nichts im Protokoll
_ADDRESS = re.compile(
    # Nur ab dem Anfang eines Worts gesucht: sonst kostete ein langes Wort quadratisch Zeit
    r"(?<!\w)\w+://\S+|(?<!\S)\S*/api/\S+|(?<!\S)\S*authSig\S*|\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?|(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}"
    # IPv6 nur mit "::" oder allen acht Gruppen: sonst träfe es auch Uhrzeiten
    r"|\[?(?<![\w:.])(?:(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}|(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,6})?::(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,6})?)(?:(?:\.\d{1,3}){3})?(?:%\w+)?(?:\](?::\d+)?)?",
    re.IGNORECASE,
)


def note_problem(key: str, action: str | None = None) -> None:
    if (found := problems.get()) is not None:
        found.append((key, action))


async def async_bounded_call(hass: HomeAssistant, domain: str, service: str, data: dict[str, Any], timeout: float | None = None, about: str = "") -> bool:
    """True, wenn der Dienst ohne Fehler und rechtzeitig fertig war. Der Aufruf selbst läuft nach dem Limit weiter (ein Skript darf länger dauern)."""
    timeout, action = SERVICE_TIMEOUT if timeout is None else timeout, f"{domain}.{service}"
    if not hass.services.has_service(domain, service):
        _LOGGER.warning("Action %s.%s does not exist", domain, service)
        note_problem("test_missing", action)
        return False
    task = hass.async_create_background_task(hass.services.async_call(domain, service, data, blocking=True), f"vzug_panel {domain}.{service}")
    task.add_done_callback(lambda done: done.cancelled() or done.exception())
    done, _pending = await asyncio.wait({task}, timeout=timeout)
    if not done:
        _LOGGER.warning("Action %s.%s did not answer within %s s", domain, service, timeout)
        note_problem("test_timeout", action)
        return False
    if (err := task.exception()) is not None:
        _LOGGER.warning("Action %s.%s failed%s: %s: %s", domain, service, f" for {about}" if about else "", type(err).__name__, _ADDRESS.sub("<address>", str(err))[:300])
        note_problem("test_error", action)
        return False
    return True

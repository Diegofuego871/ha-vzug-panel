"""Dienstaufrufe mit Zeitlimit: ein totes Gerät oder ein Fehler hält nie den Rest auf."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant

from .const import SERVICE_TIMEOUT

_LOGGER = logging.getLogger(__name__)


async def async_bounded_call(hass: HomeAssistant, domain: str, service: str, data: dict[str, Any], timeout: float = SERVICE_TIMEOUT) -> bool:
    """True, wenn der Dienst ohne Fehler und rechtzeitig fertig war. Der Aufruf selbst läuft nach dem Limit weiter (ein Skript darf länger dauern)."""
    if not hass.services.has_service(domain, service):
        _LOGGER.warning("Action %s.%s does not exist", domain, service)
        return False
    task = hass.async_create_background_task(hass.services.async_call(domain, service, data, blocking=True), f"vzug_panel {domain}.{service}")
    task.add_done_callback(lambda done: done.cancelled() or done.exception())
    done, _pending = await asyncio.wait({task}, timeout=timeout)
    if not done:
        _LOGGER.warning("Action %s.%s did not answer within %s s", domain, service, timeout)
        return False
    if (err := task.exception()) is not None:
        # Nur die Art des Fehlers: der Text kann signierte Adressen enthalten
        _LOGGER.warning("Action %s.%s failed: %s", domain, service, type(err).__name__)
        return False
    return True

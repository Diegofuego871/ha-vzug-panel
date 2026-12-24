"""Sucht V-ZUG-Geräte mit einem Rundruf im Heimnetz."""

from __future__ import annotations

import asyncio
from ipaddress import IPv4Interface

from homeassistant.components.network import async_get_adapters
from homeassistant.core import HomeAssistant

PORT = 2047
PING, PONG = b"DISCOVERY_LAN_INTERFACE_REQUEST", b"DISCOVERY_LAN_INTERFACE_RESPONSE"
SECONDS = 3.0
# Gefälschte Antworten lösen sonst beliebig viele Anfragen aus
MOST = 50


class _Answers(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.hosts: set[str] = set()

    def datagram_received(self, data: bytes, addr: tuple) -> None:
        if data.startswith(PONG) and len(self.hosts) < MOST:
            self.hosts.add(str(addr[0]))

    def error_received(self, exc: Exception) -> None:
        """Ein Netz ohne Antwort ist kein Fehler."""


async def _ask(interface: IPv4Interface) -> set[str]:
    try:
        transport, answers = await asyncio.get_running_loop().create_datagram_endpoint(_Answers, local_addr=(str(interface.ip), PORT), allow_broadcast=True)
    except OSError:
        return set()  # Anschluss belegt, etwa von einer anderen V-ZUG-Integration: dann bleibt die Eingabe von Hand
    try:
        transport.sendto(PING, (str(interface.network.broadcast_address), PORT))
        await asyncio.sleep(SECONDS)
    finally:
        transport.abort()
    return answers.hosts


async def async_discover(hass: HomeAssistant) -> list[str]:
    """Adressen aller Geräte, die in drei Sekunden antworten."""
    interfaces = [
        IPv4Interface(f"{ip['address']}/{ip['network_prefix']}") for adapter in await async_get_adapters(hass) if adapter["enabled"] for ip in adapter["ipv4"]
    ]
    found = await asyncio.gather(*(_ask(interface) for interface in interfaces if not interface.is_loopback))
    return sorted(set().union(*found))

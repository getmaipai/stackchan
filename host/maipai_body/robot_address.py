# Placement: host (the address a robot types in its Home address field)
"""The address a robot types in its Home address field: a seam over commons ``maipai_bot_host.host_address``.

Finding this computer's LAN address and name is the shared definition. What stays here is this robot's own port: the voice server listens on
``MAIPAI_XIAOZHI_PORT`` or 8765."""

from __future__ import annotations

import os
from collections.abc import Mapping

from maipai_bot_host import host_address as shared
from maipai_bot_host.host_address import (  # noqa: F401  (the names the dashboard and the installer already import)
    TEST_NET,
    Runner,
    SocketFactory,
    lan_ipv4,
    lan_ipv4s,
    local_host_name,
    mdns_name,
    outbound_ipv4,
    parse_ifconfig,
)

DEFAULT_PORT = 8765


def xiaozhi_port(env: Mapping[str, str] | None = None) -> int:
    """The port the voice server listens on: ``MAIPAI_XIAOZHI_PORT``, else 8765 (a value that is not a port number falls back to the default)."""
    raw = (env if env is not None else os.environ).get("MAIPAI_XIAOZHI_PORT", "")
    try:
        port = int(raw)
    except ValueError:
        return DEFAULT_PORT
    return port if 0 < port < 65536 else DEFAULT_PORT


def describe(
    *,
    env: Mapping[str, str] | None = None,
    socket_factory: SocketFactory | None = None,
    run: Runner | None = None,
    hostname: str | None = None,
    platform: str | None = None,
) -> dict[str, object]:
    """``host_lan_address``, ``host_name``, ``host_ip`` and ``host_port`` for this robot's voice-server port."""
    return shared.describe(xiaozhi_port(env), socket_factory=socket_factory, run=run, hostname=hostname, platform=platform)

# Placement: host (the mDNS advertisement of the voice server on the home network)
"""The host tells the home network where the robot link is: a seam over commons ``maipai_bot_host.lan_advert``.

The record shape, which the firmware track reads (docs/design/host-discovery.md): service type ``_maipai-stackchan._tcp.local.`` (the label the shipped
robots ask for), the port of the xiaozhi websocket, the instance name ``<host name>._maipai-stackchan._tcp.local.``, TXT ``v=1`` (record shape version)
and ``path=/`` (the websocket path). The compliant label ``_maipai-sc._tcp.local.`` is advertised next to it (firmware 2026-11-20 asks for it first).
The robot does not query for it everywhere yet; today it may learn this computer from the Home address field of its setup page.

How the advertisement is sent (LAN interfaces only, never fatal, its own thread) is the shared definition. What stays here is this robot's record shape.
``robot.toml`` ``[discovery] advertise = false`` turns it off."""

from __future__ import annotations

from typing import Any

from maipai_bot_host import lan_advert
from maipai_bot_host.lan_advert import Advertiser as _Shared

SERVICE_TYPE = "_maipai-stackchan._tcp.local."  # the label the shipped robots ask for (16 characters: over RFC 6763's 15; kept for one release)
SERVICE_TYPE_NEW = "_maipai-sc._tcp.local."  # the compliant label: the next firmware asks for this first and the old one as the fallback
TXT = {"v": "1", "path": "/"}
DEFAULT_LABEL = "stackchan-host"


def instance_name(hostname: str | None) -> str:
    return lan_advert.instance_name(hostname, SERVICE_TYPE, DEFAULT_LABEL)


class Advertiser(_Shared):
    """The shared advertiser with this robot's service types and record."""

    def __init__(self, port: int, **kw: Any) -> None:
        super().__init__(port, service_types=(SERVICE_TYPE, SERVICE_TYPE_NEW), txt=TXT, default_label=DEFAULT_LABEL, **kw)


def start_from_config(enabled: bool, bind_host: str, port: int, **kw: Any) -> Advertiser | None:
    """What the host calls at start: None when ``[discovery] advertise`` is off, else a started Advertiser (the caller calls ``stop`` on exit)."""
    if not enabled:
        return None
    advert = Advertiser(port, bind_host=bind_host, **kw)
    advert.start()
    return advert

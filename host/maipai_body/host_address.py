# Placement: host (the address a robot types in its Home address field)
"""This computer's address for the robot: the LAN IPv4 and the voice-server port, found without sending a packet.

The robot has no discovery yet. It learns this computer only from the Home address field on its setup page, so the dashboard shows the address to type
(the Home card and the Add a robot wizard). The IPv4 comes from a UDP ``connect`` to a TEST-NET address (RFC 5737): the system picks the outbound interface and
``getsockname`` names it, and a UDP connect sends nothing. If that fails, the text of ``ifconfig`` (or ``ip -4 addr``) is read. The loopback address, a link-local
address and an unset address are never returned; a Tailscale address (100.64.0.0/10) is used only when nothing else exists. The port is the one the host listens
on: ``MAIPAI_XIAOZHI_PORT`` or 8765."""

from __future__ import annotations

import ipaddress
import re
import socket
import sys
import subprocess
from collections.abc import Callable, Mapping

TEST_NET = ("192.0.2.1", 9)  # TEST-NET-1: reserved for documentation, never routed
DEFAULT_PORT = 8765
_INET = re.compile(r"\binet\s+(?:addr:)?(\d{1,3}(?:\.\d{1,3}){3})")
_CGNAT = ipaddress.ip_network("100.64.0.0/10")
_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$")

SocketFactory = Callable[[int, int], "socket.socket"]
Runner = Callable[[list[str]], str]


def _usable(text: str) -> ipaddress.IPv4Address | None:
    try:
        ip = ipaddress.IPv4Address(text)
    except ValueError:
        return None
    if ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip.is_multicast or ip.is_reserved:
        return None
    return ip


def outbound_ipv4(socket_factory: SocketFactory | None = None) -> str | None:
    """The IPv4 of the interface that would reach the outside, or None. A UDP connect sends no packet."""
    make = socket_factory or socket.socket
    try:
        sock = make(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.settimeout(1.0)
            sock.connect(TEST_NET)
            found = _usable(str(sock.getsockname()[0]))
        finally:
            sock.close()
    except OSError:
        return None
    return str(found) if found else None


def _rank(ip: ipaddress.IPv4Address) -> int:
    """Lower is better: a home range first (192.168, then 10, then 172.16/12, where Docker bridges live), then anything else, Tailscale last."""
    if ip in _CGNAT:
        return 9
    for rank, net in enumerate(("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")):
        if ip in ipaddress.ip_network(net):
            return rank
    return 5


def parse_ifconfig(text: str) -> str | None:
    """The best LAN IPv4 in the text of ``ifconfig`` or ``ip -4 addr``, or None. Loopback and link-local lines are skipped."""
    found = [ip for ip in (_usable(m) for m in _INET.findall(text)) if ip]
    if not found:
        return None
    return str(min(found, key=_rank))  # min keeps the first of equal ranks: the interface the system lists first


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=3, check=True).stdout


def lan_ipv4(*, socket_factory: SocketFactory | None = None, run: Runner | None = None) -> str | None:
    """This computer's LAN IPv4, or None when it has no network address."""
    ip = outbound_ipv4(socket_factory)
    if ip and _rank(ipaddress.IPv4Address(ip)) < 9:
        return ip
    for cmd in (["ifconfig"], ["ip", "-4", "addr"]):
        try:
            found = parse_ifconfig((run or _run)(cmd))
        except (OSError, subprocess.SubprocessError):
            continue
        if found:
            return found
    return ip  # a Tailscale-only computer still has an address to give


def lan_ipv4s(*, socket_factory: SocketFactory | None = None, run: Runner | None = None) -> list[str]:
    """Every LAN IPv4 of this computer (the main one first), for the advertisement on the home network. Loopback and link-local are left out."""
    found: list[str] = []
    main = lan_ipv4(socket_factory=socket_factory, run=run)
    if main:
        found.append(main)
    for cmd in (["ifconfig"], ["ip", "-4", "addr"]):
        try:
            text = (run or _run)(cmd)
        except (OSError, subprocess.SubprocessError):
            continue
        found += [str(ip) for ip in (_usable(m) for m in _INET.findall(text)) if ip and str(ip) not in found]
        break
    return found


def xiaozhi_port(env: Mapping[str, str] | None = None) -> int:
    """The port the voice server listens on: ``MAIPAI_XIAOZHI_PORT``, else 8765 (a value that is not a port number falls back to the default)."""
    import os

    raw = (env if env is not None else os.environ).get("MAIPAI_XIAOZHI_PORT", "")
    try:
        port = int(raw)
    except ValueError:
        return DEFAULT_PORT
    return port if 0 < port < 65536 else DEFAULT_PORT


def local_host_name(*, run: Runner | None = None, platform: str | None = None, fallback: str | None = None) -> str:
    """The name other devices on the home network can resolve: on a Mac the Bonjour LocalHostName (scutil), else the host name."""
    plat = platform if platform is not None else sys.platform
    if plat == "darwin":
        try:
            name = (run or _run)(["scutil", "--get", "LocalHostName"]).strip()
            if name:
                return name
        except (OSError, subprocess.SubprocessError):
            pass
    return fallback if fallback is not None else socket.gethostname()


def mdns_name(hostname: str | None) -> str | None:
    """The name form of this computer: ``<hostname>.local`` (a name that already has a dot is kept as it is), or None for no name, localhost or a name with a space."""
    name = (hostname or "").strip().rstrip(".")
    if not name or name.lower() == "localhost" or not _NAME.match(name):
        return None
    return name if "." in name else f"{name}.local"


def describe(*, env: Mapping[str, str] | None = None, socket_factory: SocketFactory | None = None, run: Runner | None = None, hostname: str | None = None, platform: str | None = None) -> dict[str, object]:
    """``host_lan_address`` (``192.0.2.10:8765``), ``host_name`` (``studio.local:8765``), ``host_ip`` and ``host_port``; the strings are empty with no network address."""
    port = xiaozhi_port(env)
    ip = lan_ipv4(socket_factory=socket_factory, run=run)
    if not ip:
        return {"host_lan_address": "", "host_name": "", "host_ip": "", "host_port": port}
    try:
        name = mdns_name(hostname if hostname is not None else local_host_name(run=run, platform=platform))
    except OSError:
        name = None
    return {"host_lan_address": f"{ip}:{port}", "host_name": f"{name}:{port}" if name else "", "host_ip": ip, "host_port": port}

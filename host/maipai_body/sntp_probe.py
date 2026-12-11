# ruff: noqa: E501
# Placement: host only (System > Time: the Test button measures this computer's clock against a time server the person chose; the unit is not involved)
"""The server name rule and the SNTP test for the time source setting (docs/user/time.md).

``check_source`` is the one definition of a valid time source on the host: the word ``host`` (any case, meaning "ask this computer"), a name made of letters, digits,
dots and dashes, or an IPv4 address, at most 63 characters (the same rule and limit as the robot's firmware, so the robot never has to refuse). ``probe`` sends one
SNTP query (RFC 4330, pure Python, standard library only) to a chosen server and measures how far this computer's clock is from it. It sends one packet and only when
the person presses Test: nothing runs in the background. A private or local address is tested like any other, because the person asked for that address."""

from __future__ import annotations

import ipaddress
import re
import socket
import struct
import threading
import time
from collections.abc import Callable

NTP_EPOCH_OFFSET = 2_208_988_800  # seconds from 1900-01-01 (NTP) to 1970-01-01 (Unix)
MAX_SOURCE = 63
TIMEOUT_S = 3.0
HOST = "host"  # the default: the robot asks this computer and contacts no time server

# The short list on the Time page: (address, plain title). The address stays visible next to the title.
POPULAR: tuple[tuple[str, str], ...] = (
    ("pool.ntp.org", "NTP Pool"),
    ("time.cloudflare.com", "Cloudflare"),
    ("time.google.com", "Google"),
    ("time.apple.com", "Apple"),
    ("time.nist.gov", "NIST"),
    ("time.windows.com", "Microsoft"),
)

_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_NAME = re.compile(rf"^{_LABEL}(?:\.{_LABEL})*$")
_DIGITS_AND_DOTS = re.compile(r"^[0-9.]+$")


class SourceError(ValueError):
    """A time source that fails the rule. ``code`` is empty, too_long or bad; the page turns it into a plain sentence."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def check_source(value: object) -> str:
    """The source as it will be saved and sent: ``host`` in lower case, or the name or address as typed (spaces around it removed, case kept)."""
    if not isinstance(value, str) or not value.strip():
        raise SourceError("empty")
    text = value.strip()
    if len(text) > MAX_SOURCE:
        raise SourceError("too_long")
    if text.lower() == HOST:
        return HOST
    if _DIGITS_AND_DOTS.match(text):  # all digits and dots must be a real IPv4 address, never a name
        try:
            ipaddress.IPv4Address(text)
        except ValueError:
            raise SourceError("bad") from None
        return text
    if not text.isascii() or not _NAME.match(text):
        raise SourceError("bad")
    return text


def build_request(now: float) -> bytes:
    """A client packet: version 4, mode 3, and the send time in the transmit field (the server echoes it back, which tells a real answer from a stray packet)."""
    seconds = int(now) + NTP_EPOCH_OFFSET
    fraction = int((now % 1) * 2**32)
    return bytes([0x23]) + bytes(39) + struct.pack("!II", seconds, fraction)


def _stamp(raw: bytes) -> float:
    seconds, fraction = struct.unpack("!II", raw)
    return seconds - NTP_EPOCH_OFFSET + fraction / 2**32


def _resolve(host: str, port: int, wait: float) -> tuple[int, tuple] | None:
    """The first address of ``host`` (IPv4 first), or None when the name is not found. A resolver that hangs is given up on after ``wait`` seconds."""
    found: list = []

    def work() -> None:
        try:
            found.extend(socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM))
        except OSError:
            pass

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(wait)
    if not found:
        return None
    pick = next((item for item in found if item[0] == socket.AF_INET), found[0])
    return pick[0], pick[4]


def probe(server: str, *, port: int = 123, timeout: float = TIMEOUT_S, clock: Callable[[], float] = time.time) -> dict:
    """Ask ``server`` for the time once. ``{"ok": True, "offset_ms": n, "server": s}`` where n is the server's time minus this computer's (positive: this computer is behind),
    or ``{"ok": False, "error": "no_answer" | "not_found" | "bad_reply", "server": s}``. A name that fails the rule raises SourceError before anything is sent."""
    name = check_source(server)
    if name == HOST:
        return {"ok": False, "error": "this_computer", "server": name}
    deadline = time.monotonic() + timeout
    target = _resolve(name, port, timeout)
    if target is None:
        return {"ok": False, "error": "not_found" if time.monotonic() < deadline else "no_answer", "server": name}
    family, address = target
    sock = socket.socket(family, socket.SOCK_DGRAM)
    try:
        sock.settimeout(max(0.05, deadline - time.monotonic()))
        sock.connect(address)  # only this peer's packets are read
        sent = clock()
        request = build_request(sent)
        sock.send(request)
        reply = sock.recv(512)
        got = clock()
    except OSError:  # a timeout is an OSError too
        return {"ok": False, "error": "no_answer", "server": name}
    finally:
        sock.close()
    if len(reply) < 48 or reply[0] & 0x07 != 4 or reply[1] == 0 or reply[0] >> 6 == 3 or reply[24:32] != request[40:48] or reply[40:48] == bytes(8):
        return {"ok": False, "error": "bad_reply", "server": name}
    t1, t2, t3, t4 = sent, _stamp(reply[32:40]), _stamp(reply[40:48]), got
    return {"ok": True, "offset_ms": round(((t2 - t1) + (t3 - t4)) / 2 * 1000), "server": name}

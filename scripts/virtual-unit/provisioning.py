#!/usr/bin/env python3
"""The virtual unit's side of installing and joining: Improv Wi-Fi over serial, the provisioning record and the captive-portal probes.

Usage as a library (tests and the install-flow rig):
    dev = ImprovDevice(scan=["Home Wi-Fi", "Garage"], join=lambda ssid, pw: pw == "correct horse")
    reply = dev.feed(frame(CMD, wifi_settings("Home Wi-Fi", "correct horse")))   # bytes of Improv packets to send back
Intent: let the app track test the install flow with no unit. Improv is the open serial Wi-Fi setup protocol (v1): packet = b"IMPROV" + version
+ type + length + data + checksum (sum of all bytes before it, modulo 256).
PENDING: docs/design/provisioning.md is not written yet and firmware has not written the provisioning record. The record fields below are a DRAFT
(RECORD_FIELDS); change them in one place when the firmware defines them. Nothing here has run on a unit.
Placement: host-side development tool; no firmware change. Upstream: none."""
from __future__ import annotations

import re
from typing import Callable

HEADER = b"IMPROV"
VERSION = 1
# packet types
T_STATE, T_ERROR, T_CMD, T_RESULT = 0x01, 0x02, 0x03, 0x04
# device states
S_AUTH_REQUIRED, S_AUTHORIZED, S_PROVISIONING, S_PROVISIONED = 0x01, 0x02, 0x03, 0x04
# error states
E_NONE, E_INVALID_RPC, E_UNKNOWN_RPC, E_UNABLE_TO_CONNECT, E_NOT_AUTHORIZED, E_UNKNOWN = 0x00, 0x01, 0x02, 0x03, 0x04, 0xFF
# RPC commands
C_WIFI, C_IDENTIFY, C_INFO, C_SCAN = 0x01, 0x02, 0x03, 0x04
ERROR_WORDS = {E_NONE: "none", E_INVALID_RPC: "invalid_rpc", E_UNKNOWN_RPC: "unknown_rpc", E_UNABLE_TO_CONNECT: "unable_to_connect",
               E_NOT_AUTHORIZED: "not_authorized", E_UNKNOWN: "unknown"}
# DRAFT shape of what the unit keeps after it is set up (key names are a guess until the firmware writes the record)
RECORD_FIELDS = ("ssid", "host", "via", "provisioned")
# every captive-portal probe a phone or computer sends; each must reach the redirect to the setup page (kept in step with host/tests/test_portal_core.py)
CAPTIVE_PROBES = ["/hotspot-detect.html", "/library/test/success.html", "/generate_204", "/gen_204", "/mobile/status.php", "/connecttest.txt",
                  "/ncsi.txt", "/check_network_status.txt", "/fwlink/", "/redirect", "/canonical.html", "/success.txt", "/connectivity-check.html",
                  "/favicon.ico", "/anything/else?x=1"]
SETUP_URL = "http://192.168.4.1/"


def checksum(data: bytes) -> int:
    return sum(data) & 0xFF


def frame(ptype: int, data: bytes) -> bytes:
    body = HEADER + bytes([VERSION, ptype, len(data)]) + data
    return body + bytes([checksum(body)])


def parse(buf: bytes) -> tuple[list[tuple[int, bytes]], bytes]:
    """Split a byte stream into (type, data) packets; a bad checksum or a short packet is dropped. Returns the packets and the bytes left over."""
    out: list[tuple[int, bytes]] = []
    while True:
        i = buf.find(HEADER)
        if i < 0:
            return out, buf[-5:] if len(buf) > 5 else buf
        buf = buf[i:]
        if len(buf) < 10:
            return out, buf
        ptype, n = buf[7], buf[8]
        if len(buf) < 9 + n + 1:
            return out, buf
        pkt, ck = buf[:9 + n], buf[9 + n]
        buf = buf[9 + n + 1:]
        if buf is not None and ck == checksum(pkt):
            out.append((ptype, pkt[9:]))


def lstr(s: str | bytes) -> bytes:
    b = s.encode() if isinstance(s, str) else s
    return bytes([len(b)]) + b


def rpc(command: int, payload: bytes) -> bytes:
    """An RPC command packet: command byte, payload length, payload."""
    return frame(T_CMD, bytes([command, len(payload)]) + payload)


def wifi_settings(ssid: str, password: str) -> bytes:
    return rpc(C_WIFI, lstr(ssid) + lstr(password))


def result_strings(data: bytes) -> list[str]:
    """The strings in an RPC result: command, length, then length-prefixed strings."""
    n, out, i = data[1], [], 2
    while i < 2 + n:
        k = data[i]
        out.append(data[i + 1:i + 1 + k].decode())
        i += 1 + k
    return out


class ImprovDevice:
    """The unit as an Improv serial device. authorize=False models a unit that wants a tap first (state 1) until authorize() is called."""

    def __init__(self, scan: list[str] | None = None, join: Callable[[str, str], bool] | None = None, authorize: bool = True,
                 name: str = "StackChan", version: str = "0.0-sim", chip: str = "ESP32-S3", device_name: str = "stackchan-A1B2",
                 redirect: str = "http://stackchan-a1b2.local/"):
        self.scan = scan or []
        self.join = join or (lambda ssid, pw: True)
        self.state = S_AUTHORIZED if authorize else S_AUTH_REQUIRED
        self.error = E_NONE
        self.info = [name, version, chip, device_name]
        self.redirect = redirect
        self.record: dict | None = None
        self.identified = 0
        self._buf = b""

    def authorize(self) -> bytes:
        self.state = S_AUTHORIZED
        return frame(T_STATE, bytes([self.state]))

    def hello(self) -> bytes:
        """What the unit sends when asked (and at start): its current state and error."""
        return frame(T_STATE, bytes([self.state])) + frame(T_ERROR, bytes([self.error]))

    def _err(self, code: int) -> bytes:
        self.error = code
        return frame(T_ERROR, bytes([code]))

    def feed(self, data: bytes) -> bytes:
        """Bytes in from the computer, bytes out to it."""
        packets, self._buf = parse(self._buf + data)
        out = b""
        for ptype, body in packets:
            if ptype != T_CMD or len(body) < 2 or len(body) != 2 + body[1]:
                out += self._err(E_INVALID_RPC)
                continue
            cmd, payload = body[0], body[2:]
            if cmd == C_IDENTIFY:
                self.identified += 1
                out += frame(T_RESULT, bytes([cmd, 0]))
            elif cmd == C_INFO:
                s = b"".join(lstr(x) for x in self.info)
                out += frame(T_RESULT, bytes([cmd, len(s)]) + s)
            elif cmd == C_SCAN:
                for n in self.scan:
                    s = lstr(n) + lstr("-55") + lstr("YES")
                    out += frame(T_RESULT, bytes([cmd, len(s)]) + s)
                out += frame(T_RESULT, bytes([cmd, 0]))
            elif cmd == C_WIFI:
                out += self._wifi(payload)
            else:
                out += self._err(E_UNKNOWN_RPC)
        return out

    def _wifi(self, payload: bytes) -> bytes:
        if self.state == S_AUTH_REQUIRED:
            return self._err(E_NOT_AUTHORIZED)
        try:
            k = payload[0]
            ssid = payload[1:1 + k].decode()
            j = 1 + k
            pw = payload[j + 1:j + 1 + payload[j]].decode()
        except (IndexError, UnicodeDecodeError):
            return self._err(E_INVALID_RPC)
        if not ssid or len(ssid) > 32 or len(pw) > 64:
            return self._err(E_INVALID_RPC)
        out = frame(T_STATE, bytes([S_PROVISIONING]))
        if self.join(ssid, pw):
            self.state, self.error = S_PROVISIONED, E_NONE
            self.record = {"ssid": ssid, "host": "", "via": "improv", "provisioned": True}
            s = lstr(self.redirect)
            return out + frame(T_STATE, bytes([self.state])) + frame(T_RESULT, bytes([C_WIFI, len(s)]) + s)
        self.state = S_AUTHORIZED
        return out + self._err(E_UNABLE_TO_CONNECT) + frame(T_STATE, bytes([self.state]))


def portal_response(path: str) -> tuple[int, str]:
    """What the setup hotspot answers: the page at "/", the scan list at /scan, and a 302 to the page for every probe and unknown path."""
    clean = path.split("?")[0].split("#")[0]
    if clean == "/":
        return 200, "text/html"
    if clean == "/scan":
        return 200, "application/json"
    return 302, SETUP_URL


def record_ok(rec: dict) -> bool:
    return bool(rec) and set(rec) == set(RECORD_FIELDS) and bool(re.fullmatch(r"[^\x00]{1,32}", rec["ssid"]))

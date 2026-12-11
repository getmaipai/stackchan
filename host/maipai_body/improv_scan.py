"""Ask the robot itself for the Wi-Fi networks around it, over the USB cable (Improv serial, version 1). Firmware: SF158, switched on from firmware b155.

Used ONLY by the install flow when the computer cannot list networks (never by the watch): opening the port restarts the robot, so the call waits for
the boot, sends the scan request, reads the answers, and closes the port. The robot starts no access point and sends nothing on the network. The
names stay on this computer and are never logged. Every failure raises ``ScanError`` with one plain reason, and the page falls back to typing, so the scan
can never block an install. Placement: host. Upstream: none."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

HEADER = b"IMPROV"
VERSION = 1
T_STATE, T_ERROR, T_COMMAND, T_RESULT = 1, 2, 3, 4
CMD_SCAN, CMD_SCAN_VENDOR = 0x04, 0xF1
CMD_ADOPTING = 0xF2  # firmware SF164 (build b159): the installer tells the robot an adoption is starting; it shows the Adopting screen (held for 10 minutes)
BOOT_WAIT_S = 2.5  # opening the port restarts the robot; it needs about two seconds to be ready
TIMEOUT_S = 10.0
BAUD = 115200

NOT_AVAILABLE = "Your robot could not look for Wi-Fi networks. Type the network name instead."
TIMED_OUT = "Your robot did not answer in time. Type the network name instead."
BUSY = "Your robot is busy looking for networks. Press Refresh in a moment, or type the network name."
OPEN_FAILED = "This computer could not talk to the robot on the cable. Type the network name instead."
NONE_FOUND = "Your robot found no 2.4 GHz networks. Press Refresh, or type the network name."


class ScanError(Exception):
    """One plain sentence for the person (``str(error)``)."""


def packet(kind: int, data: bytes) -> bytes:
    """One Improv serial packet: header, version, type, length, data, and the sum of all bytes before the checksum."""
    body = HEADER + bytes([VERSION, kind, len(data)]) + data
    return body + bytes([sum(body) & 0xFF])


def scan_request(command: int = CMD_SCAN_VENDOR) -> bytes:
    """The RPC command packet: data is {command, 0} (no arguments)."""
    return packet(T_COMMAND, bytes([command, 0]))


def packets(buffer: bytes) -> tuple[list[tuple[int, bytes]], bytes]:
    """Split a byte stream into valid Improv packets (log lines and noise between them are skipped). Returns (packets, the unread rest)."""
    found: list[tuple[int, bytes]] = []
    pos = 0
    while True:
        start = buffer.find(HEADER, pos)
        if start < 0:
            return found, buffer[max(len(buffer) - len(HEADER) + 1, pos):]
        if len(buffer) < start + 9:
            return found, buffer[start:]
        length = buffer[start + 8]
        end = start + 9 + length
        if len(buffer) < end + 1:
            return found, buffer[start:]
        body = buffer[start:end]
        if buffer[start + 6] == VERSION and sum(body) & 0xFF == buffer[end]:
            found.append((buffer[start + 7], bytes(buffer[start + 9:end])))
            pos = end + 1
        else:
            pos = start + 1


def strings(data: bytes) -> list[str]:
    """An RPC result's data is {command, total length, then length-prefixed strings}; this returns the strings."""
    out: list[str] = []
    if len(data) < 2:
        return out
    body = data[2 : 2 + data[1]]
    at = 0
    while at < len(body):
        size = body[at]
        out.append(body[at + 1 : at + 1 + size].decode("utf-8", "replace"))
        at += 1 + size
    return out


def _bars(rssi: int) -> int:
    return 4 if rssi >= -55 else 3 if rssi >= -65 else 2 if rssi >= -75 else 1 if rssi >= -85 else 0


def _network(parts: list[str]) -> dict[str, Any] | None:
    if not parts or not parts[0].strip():
        return None
    try:
        rssi = int(parts[1])
    except (IndexError, ValueError):
        rssi = -100
    auth = parts[2].lower() if len(parts) > 2 else ""
    secure = auth not in ("open", "no") if auth else True
    return {"ssid": parts[0], "rssi": rssi, "bars": _bars(rssi), "secure": secure, "ok": True, "bands": ["2.4"]}  # the robot only lists 2.4 GHz networks


def read_scan(stream: Any, command: int, *, timeout: float = TIMEOUT_S, sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> list[dict[str, Any]]:
    """Send one scan request on an open serial stream and read the answers. Raises ``ScanError``."""
    stream.write(scan_request(command))
    deadline = clock() + timeout
    rest = b""
    networks: list[dict[str, Any]] = []
    while clock() < deadline:
        chunk = stream.read(512)
        if not chunk:
            sleep(0.05)
            continue
        found, rest = packets(rest + chunk)
        for kind, data in found:
            if kind == T_ERROR:
                code = data[0] if data else 0xFF
                raise ScanError(NOT_AVAILABLE if code == 2 else BUSY)  # 2 is "unknown RPC": this firmware has no scan
            if kind != T_RESULT or not data or data[0] != command:
                continue
            parts = strings(data)
            if not parts:
                return networks  # the empty result ends the list
            if parts[0] == "error":
                raise ScanError(BUSY)
            row = _network(parts)
            if row is not None:
                networks.append(row)
    raise ScanError(TIMED_OUT)


def announce_adopting(port: str, *, open_port: Callable[[str], Any] | None = None, boot_wait: float = BOOT_WAIT_S, timeout: float = 3.0,
                      sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> str:
    """Tell the robot over the cable that an adoption starts (vendor request 0xF2), before the flash. Never raises and never blocks the install.

    Returns what happened: ``adopting`` (the robot answered and shows its Adopting screen), ``old_firmware`` (it does not know the request: ignored, the install goes on),
    ``refused`` (it answered with another error), ``no_answer`` (nothing came back in time) or ``open_failed`` (the port could not be opened)."""
    def opener(path: str) -> Any:
        import serial

        return serial.Serial(path, BAUD, timeout=0.2, write_timeout=2)

    try:
        stream = (open_port or opener)(port)
    except Exception:
        return "open_failed"
    try:
        sleep(boot_wait)
        try:
            stream.reset_input_buffer()
        except Exception:
            pass
        stream.write(scan_request(CMD_ADOPTING))
        deadline = clock() + timeout
        rest = b""
        while clock() < deadline:
            chunk = stream.read(512)
            if not chunk:
                sleep(0.05)
                continue
            found, rest = packets(rest + chunk)
            for kind, data in found:
                if kind == T_ERROR:
                    return "old_firmware" if (data[0] if data else 0xFF) == 2 else "refused"  # 2 is "unknown RPC"
                if kind == T_RESULT and data and data[0] == CMD_ADOPTING:
                    return "adopting"
        return "no_answer"
    except Exception:
        return "no_answer"
    finally:
        try:
            stream.close()
        except Exception:
            pass


def scan_robot(port: str, *, open_port: Callable[[str], Any] | None = None, boot_wait: float = BOOT_WAIT_S, timeout: float = TIMEOUT_S,
               sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    """Open the cable port, wait for the robot to boot, ask it to scan (the vendor request first, the standard one if that is refused), close the port.

    Returns the same shape as the computer's own scan: ``{ok, source: "robot", networks, current, reason}``. Never raises."""
    def opener(path: str) -> Any:
        import serial

        return serial.Serial(path, BAUD, timeout=0.2, write_timeout=2)

    started = clock()
    try:
        stream = (open_port or opener)(port)
    except Exception:
        return {"ok": False, "source": "robot", "networks": [], "current": "", "reason": OPEN_FAILED}
    try:
        sleep(boot_wait)
        try:
            stream.reset_input_buffer()
        except Exception:
            pass
        try:
            rows = read_scan(stream, CMD_SCAN_VENDOR, timeout=timeout, sleep=sleep, clock=clock)
        except ScanError as first:
            if str(first) != NOT_AVAILABLE:
                raise
            rows = read_scan(stream, CMD_SCAN, timeout=timeout, sleep=sleep, clock=clock)
        out: dict[str, Any] = {"ok": bool(rows), "source": "robot", "networks": rows, "current": "", "current_ok": False, "suggest": "", "seconds": round(clock() - started, 1)}  # how long the ask took, for the picker's wording
        if not rows:
            out["reason"] = NONE_FOUND
        return out
    except ScanError as error:
        return {"ok": False, "source": "robot", "networks": [], "current": "", "reason": str(error)}
    except Exception:
        return {"ok": False, "source": "robot", "networks": [], "current": "", "reason": OPEN_FAILED}
    finally:
        try:
            stream.close()
        except Exception:
            pass

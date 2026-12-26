# Placement: host only (the install step of the Add a robot wizard; no firmware patch)
"""This computer flashes the robot over USB: list the ports, check the signed release, write it with esptool.

Design: docs/design/install-wizard.md (Route 1). Developer notes: docs/dev/install-flash.md.

Rules this module keeps:
- The release signature and every file hash are checked (on a private copy of the files) before any byte is sent.
- The Wi-Fi password is held in a one-use holder, read once to build the settings image, and never stored in the job, a log line, an error or a response.
  The settings image is built in a private (mode 700) folder that is deleted in a ``finally``, after success, failure or cancel.
- esptool is GPL-2.0-or-later. It is installed from the package index (the optional ``flash`` extra), never copied here, and run as its own process
  (``python -m esptool``), so this repository carries none of its code.
- One job at a time. Cancel works between stages.
- The robot's id (its MAC address, the form the pairing store uses) is read with esptool ``chip-id``: once per newly appeared port by the watch, and once
  at the start of every job.
- True pre-pairing: the job makes the link key K (32 bytes, ``secrets``) and a pairing token, writes both into the robot's record (``pairkey``, ``token``)
  and, only after the flash succeeded, stores the same K and the token's digest under the robot's id (``PairingStore.adopt_prepaired``). The per-robot
  record (``install_records.py``) is saved at the same time. A failed, canceled or unplugged install stores nothing. K and the token are never logged, never in
  a response, an error or the job object, and the private folder that held them is deleted before the job waits for the robot.
- After the flash the job waits for the robot to connect, installs its character's face over the paired link, calls the robot tool
  ``self.adoption.finish`` and ends at the stage ``Hello``.
- LEGACY: a robot on firmware older than the record's ``pairkey`` (``old_firmware`` job option, or ``"record_pairkey": false`` in the release's
  ``unit-version.json``) gets the old record and ``PairingStore.expect_device`` (approved with no digits for 15 minutes) instead.
"""

from __future__ import annotations

import collections
import csv
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from maipai_bot_host import tailnet_devices

from maipai_body import improv_scan, kit_faces, wifi_scan
from maipai_body import robot_address as host_address
from maipai_body.bodies.stackchan import updater
from maipai_body.install_records import InstallRecords, valid_id

LOG = logging.getLogger(__name__)

# USB ids (vendor, product) that mean "this is probably the robot": the ESP32-S3's native USB serial/JTAG port, and its ROM bootloader
# (flashing mode). Firmware confirms the final list in its provisioning notes; this is the one place to change it.
# The ROM download mode keeps product 0x1001 on the built-in USB Serial/JTAG port (firmware's docs/design/provisioning.md, "USB ids": documented by Espressif,
# not measured), so only the separate USB-OTG ROM id 0x0002 can be told apart by id. A robot in download mode on 0x1001 reads as new or known, which starts
# the same flow.
APP_USB_IDS = frozenset({(0x303A, 0x1001)})
BOOTLOADER_USB_IDS = frozenset({(0x303A, 0x0002)})
ROBOT_USB_IDS = APP_USB_IDS | BOOTLOADER_USB_IDS

# The settings partition (NVS) the robot reads once at first boot. Offset and size match the partition table of the release.
NVS_OFFSET = 0x9000
NVS_SIZE = 0x4000
RECORD_NAMESPACE = "mp_prov"  # firmware's provisioning record (versioned); keys below are the ones it reads
RECORD_VERSION = "1"

_TOKEN = re.compile(r"[A-Za-z0-9._-]+")
TOKEN_MAX = 131
KEY_BYTES = 32
ROUTE_NAMES = {"home": 0, "own": 1, "setup": 2, "set-up-for-me": 2, "setup-for-me": 2, "set_up_for_me": 2, "stock": 3}  # the brain route, firmware's ``mode``
ROUTE_LABELS = {0: "home", 1: "own", 2: "setup", 3: "stock"}
FINISH_TOOL = "self.adoption.finish"  # the robot tool the host calls once after the first paired connection (firmware, no arguments, returns true)
APPEAR_POLLS = 120  # how many times the job looks for the robot after the flash ...
APPEAR_POLL_SECONDS = 1.0  # ... this far apart: about two minutes
BAUD = 460800
LANGUAGES = ("en", "es")
KEEP_JOBS = 8
MAX_NETWORKS = 3  # keys ssid0..ssid2 and pass0..pass2
NAME_COUNT = 7  # the robot's name is an index 0 to 6
MODES = ("new", "rebuild", "scratch")
EXPECT_SECONDS = 900  # a robot written over the cable is approved without digits for 15 minutes
UNREADABLE_RETRY_S = 10.0  # the watch looks again at a robot it could not read only after this pause
_MAC_LINE = re.compile(r"\bMAC:\s*((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})\b")

# One sentence for a robot that does not show up (owner, 2026-11-20; confirm with a photo of the real robot at the first real flash).
BOOTLOADER_HELP = "If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again."

STAGES = ("Preparing", "Erasing", "Writing settings", "Writing software", "Restarting", "Connecting", "Setting up", "Hello")
# Where each stage sits on the one progress bar (percent).
STAGE_RANGE = {
    "Preparing": (0, 10),
    "Erasing": (10, 15),
    "Writing settings": (15, 25),
    "Writing software": (25, 95),
    "Restarting": (95, 96),
    "Connecting": (96, 98),
    "Setting up": (98, 99),
    "Hello": (99, 100),
}

Runner = Callable[[Sequence[str], Callable[[str], None]], int]
Lister = Callable[[], list[dict[str, Any]]]


class InstallError(Exception):
    """A step failed. ``str(error)`` is the plain message; ``fix`` says what to do. Never carries the password or raw tool output."""

    def __init__(self, code: str, message: str | None = None, fix: str | None = None) -> None:
        known = MESSAGES.get(code, MESSAGES["internal"])
        self.code = code
        self.message = message or known[0]
        self.fix = fix or known[1]
        super().__init__(self.message)

    def view(self) -> dict[str, str]:
        return {"message": self.message, "fix": self.fix}


MESSAGES: dict[str, tuple[str, str]] = {
    "no_port": (
        "No robot port was found.",
        "Plug the robot into this computer with a USB-C data cable (a charge-only cable shows no port), then press Refresh. "
        "If it still does not appear, install the USB serial driver for your computer.",
    ),
    "port_busy": (
        "Another program is using the robot's port.",
        "Close any serial monitor, flasher or other program that talks to the robot, then try again.",
    ),
    "permission_denied": (
        "This computer did not give permission to use the robot's port.",
        "Allow your user account to use the port (on Linux, add your user to the dialout group and sign in again), then try again.",
    ),
    "bootloader_needed": (
        "The robot did not answer in flashing mode.",
        BOOTLOADER_HELP,
    ),
    "write_failed": (
        "Writing to the robot did not finish.",
        "Check that the cable stays plugged in, then try again. Retrying is safe.",
    ),
    "release_refused": (
        "This software file could not be checked.",
        "Nothing was written to your robot. Download the release again, then retry.",
    ),
    "no_release": (
        "No software release is set up on this computer.",
        "Set the release folder in robot.toml under [update] source, then try again. Nothing was written to your robot.",
    ),
    "esptool_missing": (
        "The flashing tool is not installed.",
        'Install esptool from the package index (pip install "esptool>=5,<6" in the host\'s environment), then try again.',
    ),
    "job_running": (
        "Another install is running.",
        "Wait for it to finish, or cancel it, then try again.",
    ),
    "no_network": (
        "This computer has no network address to give the robot.",
        "Connect this computer to your home network, then try again.",
    ),
    "bad_ssid": (
        "The Wi-Fi name must be 1 to 32 characters with no line breaks.",
        "Type the network name again.",
    ),
    "bad_password": (
        "The Wi-Fi password must be 8 to 63 characters, or empty for an open network.",
        "Type the password again.",
    ),
    "bad_language": (
        "The robot language must be en or es.",
        "Pick one of the two languages, then try again.",
    ),
    "bad_name": (
        "The robot's name must be at most 32 characters with no line breaks.",
        "Shorten the name, then try again.",
    ),
    "settings_failed": (
        "The robot's settings could not be prepared.",
        "Nothing was written to your robot. Check that the NVS settings generator is installed (pip install esp-idf-nvs-partition-gen in the host's "
        "environment), then try again.",
    ),
    "cable_out": (
        "The cable came out during the install.",
        "Plug it in and press Try again. Nothing half-installed is used.",
    ),
    "chip_unreadable": (
        "The robot did not tell this computer who it is.",
        BOOTLOADER_HELP + " Nothing was written.",
    ),
    "bad_mode": (
        "The install mode must be new, rebuild or scratch.",
        "Choose one of the three, then try again.",
    ),
    "confirm_needed": (
        "Confirm that you want to erase this robot's old pairing before setting it up from scratch.",
        "Tick the confirmation, then press Install again. Nothing was changed.",
    ),
    "need_password": (
        "This computer does not keep the Wi-Fi password, so Rebuild needs it again.",
        "Type the Wi-Fi password for this robot, then try again. Nothing was changed.",
    ),
    "need_key": (
        "This robot was set up with Away from home, and this computer does not keep the travel key.",
        "Paste the travel key and hub address again, or turn Away off for the rebuild, then try again. Nothing was changed.",
    ),
    "no_record": (
        "This computer has no record of that robot.",
        "Use the setup wizard to install it as a new robot. Nothing was changed.",
    ),
    "wrong_robot": (
        "The robot on the cable is not the robot you chose.",
        "Plug in the robot you chose, or pick the robot that is on the cable. Nothing was erased.",
    ),
    "known_robot": (
        "This computer already has a record for this robot.",
        "Choose Rebuild to reinstall it with its saved settings, or Set up again from scratch. Nothing was erased.",
    ),
    "bad_name_index": (
        "The robot's name must be one of the seven names, numbered 0 to 6.",
        "Pick a name from the list, then try again.",
    ),
    "bad_host": (
        "The host address is not an address.",
        "Use host, host:port or ws://host:port with a port from 1 to 65535, then try again.",
    ),
    "hub_unknown": (
        "This computer does not know a Tailscale computer by that name.",
        "Pick your computer from the list, or paste its Tailscale name, like maipai-studio.cow-tint.ts.net, then try again.",
    ),
    "bad_hub": (
        "Give the hub address and the travel key together, or neither. The key starts with tskey-.",
        "Paste both, or clear both, then try again.",
    ),
    "bad_networks": (
        "A robot can hold 1 to 3 Wi-Fi networks, added in order.",
        "Add the networks in order (a third needs a second), then try again.",
    ),
    "bad_label": (
        "The character or AI name is too long or has a line break.",
        "Pick it from the list again, then try again.",
    ),
    "bad_route": (
        "The AI route must be home, own, setup or stock (a number from 0 to 3).",
        "Pick one of the four routes, then try again.",
    ),
    "bad_face": (
        "The selected kit face record is invalid. Pick a face from the list, then try again.",
        "Pick a face from the list, then try again.",
    ),
    "need_finish": (
        "The robot can finish its own setup only when it has a name, a language and an AI route.",
        "Give all three, then try again.",
    ),
    "bad_pairkey": (
        "The pairing key is not 32 bytes.",
        "Try again. If it keeps failing, look at the host's log for the line that starts with install.",
    ),
    "bad_token": (
        "The pairing token is empty, too long or has a character the robot cannot read.",
        "Try again. If it keeps failing, look at the host's log for the line that starts with install.",
    ),
    "robot_not_seen": (
        "The robot did not connect to this computer.",
        "Check the Wi-Fi name and password, then try again. If the robot's screen is blank, unplug the cable and plug it in again first.",
    ),
    "robot_not_approved": (
        "The robot joined your Wi-Fi, but this computer did not accept it.",
        "Press Try again. That installs the software again with a fresh key.",
    ),
    "robot_no_wifi": (
        "The robot could not join your Wi-Fi.",
        "Check the Wi-Fi name and password. The robot only joins 2.4 GHz networks. Then try again.",
    ),
    "finish_failed": (
        "The robot did not finish setting up.",
        "Press Try again.",
    ),
    "internal": (
        "The install stopped unexpectedly.",
        "Try again. If it keeps failing, look at the host's log for the line that starts with install.",
    ),
}


# Ports ---------------------------------------------------------------------------------------------------------------------------------------


def hardware_allowed() -> bool:
    """False while the test suite runs (pytest sets PYTEST_CURRENT_TEST) unless MAIPAI_ALLOW_HARDWARE=1, and whenever MAIPAI_NO_USB is set. A test must
    never open a real serial port: opening one resets the robot on the bench into download mode."""
    if os.environ.get("MAIPAI_NO_USB"):
        return False
    return not os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("MAIPAI_ALLOW_HARDWARE") == "1"


def mac_from_serial(serial: object) -> str | None:
    """The robot's own USB serial number IS its MAC address ('02:00:5E:00:53:01'): the id can be read from the port list without opening the port."""
    text = str(serial or "").strip().lower()
    return text if re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", text) else None


def list_ports() -> list[dict[str, Any]]:
    """USB serial ports on this computer: ``{path, description, vid, pid, serial}``. Ports with no USB id (Bluetooth, console) are left out."""
    if not hardware_allowed():
        return []
    from serial.tools import list_ports as serial_ports

    found: list[dict[str, Any]] = []
    for info in serial_ports.comports():
        path = str(info.device)
        if info.vid is None or (sys.platform == "darwin" and "/tty." in path):  # on a Mac every port shows twice; cu is the one to open
            continue
        found.append({"path": path, "description": str(info.description or path), "vid": info.vid, "pid": info.pid, "serial": getattr(info, "serial_number", None)})
    return found


def probe_port(path: str) -> None:
    """Open and close the port to find out early that it is busy or not allowed. Raises ``InstallError``."""
    import serial

    if not hardware_allowed():
        raise InstallError("no_port")
    try:
        serial.Serial(path, 115200, timeout=0.2, dsrdtr=False, rtscts=False).close()
    except (serial.SerialException, OSError) as error:
        raise InstallError(_port_code(str(error))) from None


def _port_code(text: str) -> str:
    low = text.lower()
    if "permission denied" in low or "errno 13" in low or "access is denied" in low:
        return "permission_denied"
    if "no such file" in low or "errno 2]" in low or "could not find" in low:
        return "no_port"
    return "port_busy"


# Release check -------------------------------------------------------------------------------------------------------------------------------


def _load(folder: Path | None, key: Path | None, preset: str | None) -> updater.VerifiedRelease:
    if folder is None:
        raise InstallError("no_release")
    try:
        return updater.load_release(folder, public_key=key, preset=preset)
    except updater.UpdateRefused as error:
        raise InstallError("release_refused", message=str(error)) from None


# esptool -------------------------------------------------------------------------------------------------------------------------------------


def esptool_available() -> bool:
    return find_spec("esptool") is not None


def esptool_runner(args: Sequence[str], on_line: Callable[[str], None]) -> int:
    """Run ``python -m esptool <args>`` and hand every output line (esptool redraws progress with a carriage return) to ``on_line``."""
    if not hardware_allowed():
        raise OSError("esptool is not run while the tests run: it would reset a real robot. Set MAIPAI_ALLOW_HARDWARE=1 to allow it on purpose.")
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "esptool", *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
    )
    assert process.stdout is not None
    pending = b""
    while chunk := process.stdout.read1(4096):  # type: ignore[attr-defined]
        pending += chunk
        *lines, pending = re.split(rb"[\r\n]+", pending)
        for line in lines:
            if line.strip():
                on_line(line.decode("utf-8", "replace").strip())
    if pending.strip():
        on_line(pending.decode("utf-8", "replace").strip())
    return process.wait()


def _v5(args: list[str]) -> list[str]:
    """esptool 5 spells commands and options with hyphens; the updater's command still uses the older underscores, which 5 accepts with a warning."""
    names = {"write_flash": "write-flash", "--flash_size": "--flash-size"}
    return [names.get(a, a) for a in args]


_PERCENT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")


def classify_failure(tail: Sequence[str], default: str = "write_failed") -> str:
    """Pick the error word from the last lines esptool printed. The raw lines are never shown."""
    text = "\n".join(tail).lower()
    if "permission denied" in text or "errno 13" in text or "access is denied" in text:
        return "permission_denied"
    if "no such file" in text or "errno 2]" in text:
        return "no_port"
    if "resource busy" in text or "errno 16" in text or "in use" in text or "port is busy" in text:
        return "port_busy"
    if any(w in text for w in ("device disconnected", "device not configured", "errno 6]", "input/output error", "no such device", "clearcommerror", "returned no data")):
        return "cable_out"
    if any(w in text for w in ("wrong boot mode", "no serial data received", "failed to connect", "invalid head of packet", "timed out waiting for packet")):
        return "bootloader_needed"
    return default


# Settings image ------------------------------------------------------------------------------------------------------------------------------


def build_nvs_image(csv_path: Path, out_path: Path, size: int) -> None:
    """Turn the settings CSV into the NVS partition image with ESP-IDF's generator (the same one ``xiaozhi/provision.py`` uses).

    The generator's own output is never passed on: on a failure it can quote the CSV, which holds the Wi-Fi password."""
    from maipai_body.bodies.stackchan.xiaozhi import provision

    generator = provision._nvs_generator()
    result = subprocess.run(
        [provision._tool_python(generator), generator, "generate", str(csv_path), str(out_path), hex(size)],
        check=False,
        capture_output=True,
    )
    if result.returncode or not out_path.is_file() or out_path.stat().st_size != size:
        raise RuntimeError("the NVS generator failed")
    out_path.chmod(0o600)


def nvs_region(release: updater.VerifiedRelease) -> tuple[int, int]:
    """(offset, size) of the NVS partition in the release's own partition table; the constants above are the fallback."""
    table = next((p for p in release.parts if p["offset"] == updater.PARTITION_TABLE_OFFSET), None)
    if table is not None:
        data = (release.folder / table["path"]).read_bytes()
        for index in range(0, len(data) - 31, 32):
            magic, kind, subtype, offset, size = struct.unpack("<2sBBII", data[index : index + 12])
            if magic != b"\xaa\x50":
                break
            if kind == 1 and subtype == 2 and size:
                return offset, size
    return NVS_OFFSET, NVS_SIZE


def host_url(typed: str) -> str:
    """The setup page's rule for a host address (firmware ``mp_host_url``, ``scripts/provision-nvs.py``): host, host:port or ws://host:port."""
    if not typed:
        return ""
    rest, scheme = typed, "ws"
    if rest.startswith("ws://"):
        rest = rest[5:]
    elif rest.startswith("wss://"):
        scheme, rest = "wss", rest[6:]
    elif "://" in rest:
        raise InstallError("bad_host")
    if not rest or not re.fullmatch(r"[A-Za-z0-9.\-:_]+", rest) or rest.count(":") > 1:
        raise InstallError("bad_host")
    if ":" in rest:
        name, port = rest.split(":")
        if not name or not port.isdigit() or len(port) > 5 or not 1 <= int(port) <= 65535:
            raise InstallError("bad_host")
        return f"{scheme}://{rest}"
    return f"{scheme}://{rest}:{host_address.DEFAULT_PORT}"


def validate_record(
    networks: Sequence[tuple[str, str]],
    host: str,
    name_index: int | None,
    lang: str | None,
    hub: str,
    tskey: str,
    *,
    pairkey: bytes | None = None,
    mode: int | None = None,
    finish: bool = False,
    kit: Mapping[str, str] | None = None,
    token: str = "",
) -> None:
    """The provisioning record's rules, the same as firmware's (docs/design/provisioning.md; ``maipai_prov_core.h``, ``scripts/provision-nvs.py``). Raises
    ``InstallError`` with the plain message for the first thing wrong. The parity tests in ``tests/test_install_watch.py`` hold firmware's table and, when
    firmware's writer is reachable, run it on the same input."""
    if not networks:
        raise InstallError("bad_ssid")
    if len(networks) > MAX_NETWORKS:
        raise InstallError("bad_networks")
    for ssid, password in networks:
        _text(ssid, "bad_ssid", 1, 32)
        _check_password(password)
    host_url(host)
    if name_index is not None and (isinstance(name_index, bool) or not isinstance(name_index, int) or not 0 <= name_index < NAME_COUNT):
        raise InstallError("bad_name_index")
    if lang is not None and (not isinstance(lang, str) or lang.lower() not in LANGUAGES):
        raise InstallError("bad_language")
    if bool(hub) != bool(tskey) or (tskey and (not tskey.startswith("tskey-") or _has_control(tskey) or _has_control(hub))):
        raise InstallError("bad_hub")
    if pairkey is not None and (not isinstance(pairkey, bytes) or len(pairkey) != KEY_BYTES):
        raise InstallError("bad_pairkey")
    if mode is not None and (isinstance(mode, bool) or not isinstance(mode, int) or not 0 <= mode <= 3):
        raise InstallError("bad_route")
    if kit:
        recipe, ids, palette, version = (kit.get(key) for key in ("kit_recipe", "kit_ids", "kit_pal", "kit_ver"))
        if set(kit) != {"kit_recipe", "kit_ids", "kit_pal", "kit_ver"} or not isinstance(recipe, str) or not re.fullmatch(r"[a-z0-9-]{1,24}", recipe):
            raise InstallError("bad_face", message="The selected kit face record is invalid. Pick a face from the list, then try again.")
        if not isinstance(ids, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:,(?:0|[1-9][0-9]{0,2})){12}", ids) or any(int(v) > 255 for v in ids.split(",")):
            raise InstallError("bad_face", message="The selected kit face record is invalid. Pick a face from the list, then try again.")
        if not isinstance(palette, str) or not re.fullmatch(r"[0-9a-f]{6}(?:,[0-9a-f]{6}){16}", palette) or not isinstance(version, str) or not version.isdecimal() or not 0 <= int(version) <= 255:
            raise InstallError("bad_face", message="The selected kit face record is invalid. Pick a face from the list, then try again.")
    if token and (not isinstance(token, str) or len(token) > TOKEN_MAX or not _TOKEN.fullmatch(token)):
        raise InstallError("bad_token")
    if finish and (name_index is None or lang is None or mode is None):
        raise InstallError("need_finish")


def settings_rows(
    networks: Sequence[tuple[str, str]],
    host: str,
    name_index: int | None,
    lang: str | None,
    hub: str,
    tskey: str,
    *,
    pairkey: bytes | None = None,
    mode: int | None = None,
    kit: Mapping[str, str] | None = None,
    token: str = "",
    finish: bool = False,
) -> list[list[str]]:
    """The provisioning record as CSV rows for ESP-IDF's generator, in the order and types of firmware's writer (``scripts/provision-nvs.py``): the
    namespace, ``ver`` u8, ``ssid<i>`` and ``pass<i>`` strings (an empty password means an open network), ``host``, ``name`` u8 (index 0 to 6), ``lang``,
    ``hub`` and ``tskey`` together, ``pairkey`` (32 bytes, hex2bin), ``mode`` u8 (the brain route 0 to 3), the fixed legacy face words, and optional flat kit keys,
    ``token``, ``finish`` u8 (1 only when the name, language and route are all there). ``done`` is never written: the robot sets it."""
    rows = [
        ["key", "type", "encoding", "value"],
        [RECORD_NAMESPACE, "namespace", "", ""],
        ["ver", "data", "u8", RECORD_VERSION],
    ]
    for index, (ssid, password) in enumerate(networks):
        rows.append([f"ssid{index}", "data", "string", ssid])
        rows.append([f"pass{index}", "data", "string", password])
    if host:
        rows.append(["host", "data", "string", host])
    if name_index is not None:
        rows.append(["name", "data", "u8", str(name_index)])
    if lang:
        rows.append(["lang", "data", "string", lang.lower()])
    if hub:
        rows.append(["hub", "data", "string", hub])
        rows.append(["tskey", "data", "string", tskey])
    if pairkey is not None:
        rows.append(["pairkey", "data", "hex2bin", pairkey.hex()])
    if mode is not None:
        rows.append(["mode", "data", "u8", str(mode)])
    for key, value in (kit or {}).items():
        rows.append([key, "data", "u8" if key == "kit_ver" else "string", str(value)])
    if token:
        rows.append(["token", "data", "string", token])
    if finish:
        rows.append(["finish", "data", "u8", "1"])
    return rows


def route_number(route: Any, brain: str = "") -> int | None:
    """The brain route as firmware's ``mode`` number: from ``route`` (a name or 0 to 3), else from the brain label when that is one of the route names, else None."""
    if route is None or route == "":
        return ROUTE_NAMES.get(brain.strip().lower()) if brain else None
    if isinstance(route, bool):
        raise InstallError("bad_route")
    if isinstance(route, int) and 0 <= route <= 3:
        return route
    if isinstance(route, str) and route.strip().lower() in ROUTE_NAMES:
        return ROUTE_NAMES[route.strip().lower()]
    raise InstallError("bad_route")


class _Secret:
    """Holds the Wi-Fi password until it is taken once. Its text form shows nothing."""

    __slots__ = ("_value",)

    def __init__(self, *values: str) -> None:
        self._value: tuple[str, ...] | None = values

    def take(self) -> tuple[str, ...]:
        value, self._value = self._value or (), None
        return value

    def clear(self) -> None:
        self._value = None

    def __repr__(self) -> str:
        return "<secret>"


class _Pair:
    """The link key K and the pairing token of one job. Its text form shows nothing; ``clear`` drops both."""

    __slots__ = ("key", "token")

    def __init__(self) -> None:
        self.key: bytes | None = secrets.token_bytes(KEY_BYTES)  # the host's CSPRNG, one key per job
        self.token: str | None = secrets.token_urlsafe(32)

    def clear(self) -> None:
        self.key = self.token = None

    def __repr__(self) -> str:
        return "<secret>"


# Job -----------------------------------------------------------------------------------------------------------------------------------------


class _Canceled(Exception):
    pass


class Job:
    """What the page polls: stage, percent, done, error. Holds no password."""

    def __init__(self, job_id: str, version: str = "") -> None:
        self.id = job_id
        self.version = version
        self.device_id = ""  # the robot's id (its MAC address); not a secret
        self.stage = "Preparing"
        self.percent = 0
        self.done = False
        self.error: dict[str, str] | None = None
        self.warning = ""
        self.told = ""  # what the adoption announce got back (adopting, old_firmware, no_answer...): only a short word, shown to the page
        self.canceled = False
        self.history: list[tuple[str, int]] = []
        self.stages_seen: list[str] = []
        self._finished = threading.Event()
        self._lock = threading.Lock()

    def enter(self, stage: str) -> None:
        with self._lock:
            if self.canceled:
                raise _Canceled
            self.stage = stage
            self.stages_seen.append(stage)
        self.advance(STAGE_RANGE[stage][0])
        LOG.info("install job %s: %s", self.id, stage)

    def check(self) -> None:
        """Stop here when the owner pressed Cancel (used while the job waits for the robot)."""
        with self._lock:
            if self.canceled:
                raise _Canceled

    def advance(self, percent: float) -> None:
        with self._lock:
            self.percent = max(self.percent, min(99, int(percent)))
            self.history.append((self.stage, self.percent))

    def request_cancel(self) -> None:
        with self._lock:
            if not self.done:
                self.canceled = True

    def view(self) -> dict[str, Any]:
        with self._lock:
            out: dict[str, Any] = {"stage": self.stage, "percent": self.percent, "done": self.done, "version": self.version}
            if self.device_id:
                out["device_id"] = self.device_id
            if self.error:
                out["error"] = dict(self.error)
            if self.warning:
                out["warning"] = self.warning
            if self.told:
                out["told"] = self.told
            if self.canceled:
                out["canceled"] = True
            return out

    def finish(self, *, error: InstallError | None = None, warning: str = "", stopped: bool = False) -> None:
        with self._lock:
            if error is not None:
                self.error = error.view()
            elif not stopped:
                self.percent = 100
                self.history.append((self.stage, 100))
            self.warning = warning
            self.done = True
        self._finished.set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._finished.wait(timeout)


# Service -------------------------------------------------------------------------------------------------------------------------------------


@dataclass
class _Plan:
    """Everything one job needs. The passwords and the travel key sit in ``secret`` (and ``keep`` when the owner chose to remember the password)."""

    mode: str
    port: str
    ssids: list[str]
    secret: _Secret  # the passwords of the networks in order, then the travel key
    keep: _Secret | None
    host: str
    name: str
    name_index: int | None
    lang: str
    character: str
    brain: str
    hub: str
    away: bool
    device_id: str  # the robot the owner chose (Rebuild, optionally From scratch); empty means whatever is on the cable
    remember_wifi: bool
    route: int | None = None  # the brain route (firmware ``mode``), None when the label is not one of the four
    kit_face: str = ""
    old_firmware: bool = False  # LEGACY: the robot's firmware has no ``pairkey`` in its record; use the pre-approval
    pair: _Pair | None = None  # K and the token, made by the job and gone with it
    prov: tuple[str, dict[str, Any] | None] | None = None  # the provisional pairing record stored before the flash: (device id, the record it replaced)


class FlashService:
    """Ports, the watch, the release check and the one install job. Every outside effect is injectable so tests need no robot."""

    def __init__(
        self,
        *,
        source: Callable[[], Path | None],
        public_key: Callable[[], Path | str | None] | None = None,
        preset: str | None = None,
        language: str = "en",
        lister: Lister | None = None,
        probe: Callable[[str], None] | None = None,
        runner: Runner | None = None,
        nvs_builder: Callable[[Path, Path, int], None] | None = None,
        host_lookup: Callable[[], dict[str, Any]] | None = None,
        have_esptool: Callable[[], bool] | None = None,
        watch_reads_chip: bool = False,
        tailnet_runner: Any = None,
        tmp_root: Path | None = None,
        records: InstallRecords | None = None,
        pairing: Callable[[], Any] | None = None,
        clock: Callable[[], float] | None = None,
        online: Callable[[str], bool] | None = None,
        apply_character: Callable[[str, str], Any] | None = None,
        call_tool: Callable[[str, str, dict[str, Any]], Any] | None = None,
        sleep: Callable[[float], None] | None = None,
        scanner: Callable[[], dict[str, Any]] | None = None,
        robot_scanner: Callable[[str], dict[str, Any]] | None = None,
        adopt_announcer: Callable[[str], str] | None = None,
        robot_scan: bool | None = None,
    ) -> None:
        self._announce_default = adopt_announcer is None  # the real one opens the port: it is refused while the tests run
        self._announcer = adopt_announcer or improv_scan.announce_adopting  # tells the robot an adoption starts (firmware SF164); a robot that does not know it is ignored
        self._announce = os.environ.get("MAIPAI_ANNOUNCE_ADOPTING", "1") != "0"
        self._robot_default = robot_scanner is None  # the real one opens the port: it is refused while the tests run
        self._robot_scanner = robot_scanner or improv_scan.scan_robot  # asks the robot over the cable; used only from the install flow, never by the watch
        self._robot_scan = (os.environ.get("MAIPAI_ROBOT_WIFI_SCAN", "1") != "0") if robot_scan is None else robot_scan
        self._scanner = scanner or wifi_scan.scan  # nearby Wi-Fi networks, scanned on this computer only
        self._source = source
        self._public_key = public_key or (lambda: None)
        self._preset = preset
        self._language = language if language in LANGUAGES else "en"
        self._lister = lister or list_ports
        self._probe = probe or probe_port
        self._runner = runner or esptool_runner
        self._nvs_builder = nvs_builder or build_nvs_image
        self._host_lookup = host_lookup or host_address.describe
        self._have_esptool = have_esptool or esptool_available
        self._tailnet_runner = tailnet_runner  # None: the real local tailscale command; tests pass a fake
        self._watch_reads_chip = watch_reads_chip  # False: the watch never opens the port (opening it resets the robot into download mode); the id comes from the USB serial number
        self._tmp_root = tmp_root
        self._records = records
        self._pairing = pairing or (lambda: None)
        self._clock = clock or time.monotonic
        # After the flash: ``online(device_id)`` says whether the robot is connected, ``apply_character(device_id, character)`` installs its face over the
        # paired link, ``call_tool(device_id, name, arguments)`` calls a robot tool and returns the raw answer. Without ``online`` and ``call_tool`` the job ends at "Restarting".
        self._online = online
        self._apply_character = apply_character
        self._call_tool = call_tool
        self._sleep = sleep or time.sleep
        self._appear_polls = APPEAR_POLLS
        self._lock = threading.Lock()
        self._watch_lock = threading.Lock()
        self._seen: dict[str, dict[str, Any]] = {}  # port path -> {ids, chip_id, at}: the watch reads each newly appeared port once
        self._jobs: collections.OrderedDict[str, Job] = collections.OrderedDict()

    # reads

    def ports(self) -> dict[str, Any]:
        ports = [dict(p, likely_robot=(p.get("vid"), p.get("pid")) in ROBOT_USB_IDS) for p in self._lister()]
        view: dict[str, Any] = {"ports": ports}
        if not ports:
            view["error"] = InstallError("no_port").view()
        return view

    def release(self) -> dict[str, Any]:
        """``{version, ok}`` for the release this computer would flash; ``error`` says why not."""
        try:
            release = _load(self._source(), self._key(), self._preset)
        except InstallError as error:
            return {"version": "", "ok": False, "error": error.view()}
        view: dict[str, Any] = {"version": release.version, "ok": True}
        if (release.folder / "DEV-TEST-RELEASE.txt").is_file() or (release.folder / "TEST-KEY-NOT-FOR-RELEASE.txt").is_file():
            view["dev"] = True  # the page says so plainly: this is a development build, never a release
            view["note"] = "Development build, signed with a test key"
        return view

    def _key(self) -> Path | None:
        key = self._public_key()
        return Path(key) if key else None

    def job(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def status(self, job_id: str) -> dict[str, Any] | None:
        job = self.job(job_id)
        return job.view() if job else None

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        job = self.job(job_id)
        if job is None:
            return None
        job.request_cancel()
        return job.view()

    # the watch

    def watch(self) -> dict[str, Any]:
        """What is plugged in, for the page's one-second poll: ``{state: none|new|known|other|bootloader|unreadable, port?, description?, chip_id?, robot?}``.

        The chip id costs one esptool call, made once for each newly appeared port and kept until the port disappears. A robot that could not be read is
        looked at again only after ``UNREADABLE_RETRY_S``. While an install holds the port the watch reads nothing (``busy`` is true)."""
        ports = self._lister()
        with self._watch_lock:
            ids = {p["path"]: (p.get("vid"), p.get("pid")) for p in ports}
            self._seen = {path: entry for path, entry in self._seen.items() if ids.get(path) == entry["ids"]}
            if not ports:
                return {"state": "none"}
            robots = [p for p in ports if (p.get("vid"), p.get("pid")) in ROBOT_USB_IDS]
            if not robots:
                return {"state": "other", "port": ports[0]["path"], "description": ports[0].get("description") or ports[0]["path"]}
            if any(not job.done for job in self._jobs.values()):
                return {"state": "none", "busy": True}
            robot = robots[0]
            path = robot["path"]
            base = {"port": path, "description": robot.get("description") or path}
            bootloader = (robot.get("vid"), robot.get("pid")) in BOOTLOADER_USB_IDS
            now = self._clock()
            entry = self._seen.get(path)
            if entry is None or (entry["chip_id"] is None and now - entry["at"] >= UNREADABLE_RETRY_S):
                chip_id = mac_from_serial(robot.get("serial"))  # read from the port list: the port is NOT opened
                if chip_id is None and self._watch_reads_chip:
                    if not self._have_esptool():
                        return {"state": "bootloader" if bootloader else "unreadable", **base, "error": InstallError("esptool_missing").view()}
                    chip_id, _ = self._read_chip(path)
                entry = self._seen[path] = {"ids": ids[path], "chip_id": chip_id, "at": now}
            chip_id = entry["chip_id"]
            known = self._records.get(chip_id) if (self._records and chip_id) else None
            view: dict[str, Any] = dict(base)
            if chip_id:
                view["chip_id"] = chip_id
            if known:
                view["robot"] = {"device_id": known["device_id"], "name": known["name"]}
            view["state"] = "bootloader" if bootloader else "unreadable" if not chip_id else "known" if known else "new"
            return view

    def _tell_robot_adoption_starts(self, port: str) -> str:
        """Over the cable, before any flash: the robot shows its Adopting screen (firmware SF164). Nothing here can stop the install: an old robot, a silent one or a port that
        will not open all just continue (the answer is only logged, never the port's content)."""
        if not self._announce or (self._announce_default and not hardware_allowed()):
            return ""
        try:
            answer = self._announcer(port)
        except Exception as error:
            answer = f"failed ({type(error).__name__})"
        LOG.info("install: told the robot an adoption starts: %s", answer)
        return answer

    def robot_wifi(self, port: str = "") -> dict[str, Any]:
        """Ask the robot on the cable for the Wi-Fi networks around it (opens the port: the robot restarts once). Never during an install, never when the flag is off,
        never in the tests; always an answer in the shape of the computer's own scan, with a plain reason when it did not work."""
        off = {"ok": False, "source": "robot", "networks": [], "current": "", "reason": improv_scan.NOT_AVAILABLE}
        if not self._robot_scan or (self._robot_default and not hardware_allowed()):
            return off
        with self._watch_lock:
            if any(not job.done for job in self._jobs.values()):
                return {**off, "reason": "An install is running. Wait for it to finish."}
            robots = [p for p in self._lister() if (p.get("vid"), p.get("pid")) in ROBOT_USB_IDS]
        path = port if any(p["path"] == port for p in robots) else (robots[0]["path"] if robots else "")
        if not path:
            return {**off, "reason": "No robot is on the cable. Plug it in, then press Refresh, or type the network name."}
        return self._robot_scanner(path)

    def _read_chip(self, port: str) -> tuple[str | None, list[str]]:
        """The robot's id (its MAC address, lower case, the pairing store's form) and the last output lines. ``None`` when it could not be read."""
        tail: collections.deque[str] = collections.deque(maxlen=40)
        found: list[str] = []

        def on_line(line: str) -> None:
            tail.append(line)
            match = _MAC_LINE.search(line)
            if match:
                found.append(match.group(1).lower())

        try:
            code = self._runner(["--chip", "esp32s3", "--port", port, "--after", "no-reset", "chip-id"], on_line)
        except Exception as error:  # never log the text: it is tool output
            LOG.warning("install: reading the chip id failed: %s", type(error).__name__)
            return None, list(tail)
        if code != 0 or not found or not valid_id(found[-1]):
            return None, list(tail)
        return found[-1], list(tail)

    # records

    def records_view(self) -> list[dict[str, Any]]:
        return self._records.all() if self._records else []

    def forget(self, device_id: str) -> bool:
        """Remove the robot's record and its remembered Wi-Fi password. The pairing record is the pairing store's and stays."""
        return bool(self._records and valid_id(device_id) and self._records.forget(device_id))

    def unremember(self, device_id: str) -> bool:
        """The owner unticked "Remember my Wi-Fi password": delete the password. False when there is no such robot."""
        if not (self._records and valid_id(device_id) and self._records.get(device_id)):
            return False
        self._records.forget_wifi(device_id)
        self._records.set_remember_flag(device_id, False)
        return True

    # start

    def start(
        self,
        *,
        port: str,
        ssid: str = "",
        password: Any = None,
        name: str = "",
        lang: str | None = None,
        ssid2: str = "",
        password2: Any = None,
        ssid3: str = "",
        password3: Any = None,
        name_index: int | None = None,
        character: str = "",
        brain: str = "",
        hub: str = "",
        tskey: str = "",
        mode: str = "new",
        device_id: str = "",
        confirm_erase: Any = None,
        remember_wifi: Any = None,
        away: Any = None,
        route: Any = None,
        kit_face: str = "",
        old_firmware: Any = None,
    ) -> str:
        """Check the request and start the job; returns the job id. Raises ``InstallError`` before anything is touched.

        ``mode``: ``new`` (a robot this computer has no record of), ``rebuild`` (reinstall the current signed release and write the saved record again; the Wi-Fi
        password comes from the body or the remembered one) or ``scratch`` (like new, and after the flash succeeds the old pairing and record are removed;
        needs ``confirm_erase`` to be exactly ``True``). ``password`` None means "not given"; an empty string is an open network.

        ``route`` is the brain route (``home``, ``own``, ``setup``, ``stock`` or 0 to 3); without it the brain label is read when it is one of those names.
        ``kit_face`` is a recipe id from the vendored kit face list. The three legacy face words are fixed compatibility values. ``old_firmware`` is the LEGACY switch."""
        if mode not in MODES:
            raise InstallError("bad_mode")
        if mode == "scratch" and confirm_erase is not True:
            raise InstallError("confirm_needed")
        device_id = device_id.lower() if isinstance(device_id, str) else ""
        record = None
        if mode == "rebuild":
            record = self._records.get(device_id) if (self._records and valid_id(device_id)) else None
            if record is None:
                raise InstallError("no_record")
        elif device_id and not valid_id(device_id):
            raise InstallError("wrong_robot")
        hub, tskey = (hub or "").strip(), (tskey or "").strip()
        if hub and tskey:
            hub = tailnet_devices.resolve(hub, self._tailnet_runner) or ""
            if not hub:
                raise InstallError("hub_unknown")
        if record is not None:
            ssids = list(record["ssids"])
            name, name_index, lang = record["name"], record.get("name_index"), record["lang"]
            character, brain = record["character"], record["brain"]
            given = [password, password2, password3][: len(ssids)]
            remembered = self._records.remembered_wifi(device_id) or ()
            passwords = []
            for index, value in enumerate(given):
                if value is None:
                    value = remembered[index] if index < len(remembered) else None
                if value is None:
                    raise InstallError("need_password")
                passwords.append(value)
            if record["away"] and not tskey and away is not False:
                raise InstallError("need_key")
            remember = record.get("remember_wifi", False) if remember_wifi is None else remember_wifi is True
        else:
            ssids = [x for x in (ssid, ssid2, ssid3)]
            passwords = [password, password2, password3]
            while ssids and ssids[-1] == "":
                ssids.pop()
                passwords.pop()
            if "" in ssids[1:]:
                raise InstallError("bad_networks")
            passwords = passwords[: len(ssids)]
            remember = remember_wifi is True
        lang = lang or self._language
        name = _text(name or "", "bad_name", 0, 32)
        character, brain = _label(character), _label(brain)
        number = route_number(route, brain)
        if route not in (None, "") and not brain:
            brain = ROUTE_LABELS[number] if number is not None else ""
        kit_face = kit_face or kit_faces.default_face()["id"]
        try:
            kit_faces.get(kit_face)
        except kit_faces.KitFaceError as error:
            raise InstallError("bad_face", message=str(error)) from error
        validate_record(list(zip(ssids, passwords)), "", name_index, lang, hub, tskey, mode=number)
        lang = lang.lower()
        with self._lock:
            if any(not job.done for job in self._jobs.values()):
                raise InstallError("job_running")
            if not isinstance(port, str) or port.startswith("-") or port not in {p["path"] for p in self._lister()}:
                raise InstallError("no_port")
            if not self._have_esptool():
                raise InstallError("esptool_missing")
            address = self._host_lookup()
            if not address.get("host_ip"):
                raise InstallError("no_network")
            host = f"{address['host_ip']}:{address.get('host_port') or host_address.DEFAULT_PORT}"
            self._probe(port)
            job = Job(os.urandom(6).hex())
            self._jobs[job.id] = job
            while len(self._jobs) > KEEP_JOBS:
                self._jobs.popitem(last=False)
        plan = _Plan(
            mode=mode,
            port=port,
            ssids=ssids,
            secret=_Secret(*passwords, tskey),
            keep=_Secret(*passwords) if remember else None,
            host=host,
            name=name,
            name_index=name_index,
            lang=lang,
            character=character,
            brain=brain,
            hub=hub,
            away=bool(tskey),
            device_id=device_id,
            remember_wifi=remember,
            route=number,
            kit_face=kit_face,
            old_firmware=old_firmware is True,
        )
        del password, password2, password3, passwords, tskey
        threading.Thread(target=self._run, args=(job, plan), name="install-flash", daemon=True).start()
        return job.id

    # the job

    def _run(self, job: Job, plan: _Plan) -> None:
        workdir: Path | None = None
        warning = ""
        failure: InstallError | None = None
        stopped = False
        try:
            job.enter("Preparing")
            job.told = self._tell_robot_adoption_starts(plan.port)
            workdir = Path(tempfile.mkdtemp(prefix="stackchan-install-", dir=self._tmp_root))
            workdir.chmod(0o700)
            release = self._verified_copy(workdir)
            job.version = release.version
            legacy = plan.old_firmware or _release_is_legacy(release)
            if not legacy and self._pairing() is not None:
                plan.pair = _Pair()  # K and the token exist only for this job, and only when there is a pairing store to keep them
            nvs_offset, nvs_size = nvs_region(release)
            image = workdir / "settings.bin"
            self._build_settings(workdir, image, plan, nvs_size, legacy)
            device_id = self._check_robot(plan)  # still nothing written: a wrong or unreadable robot stops here
            job.device_id = device_id
            pairing = self._pairing()
            if pairing is not None and plan.pair is not None and plan.pair.key is not None and plan.pair.token is not None:
                # The robot connects a few seconds after it boots and the host must already know it by then: store the record BEFORE the flash,
                # provisional. It becomes final when the robot is seen; any failure, cancel or timeout removes it and puts back the one it replaced.
                plan.prov = (device_id, pairing.begin_provisional(device_id, plan.pair.key, hashlib.sha256(plan.pair.token.encode()).hexdigest()))
            port = plan.port
            common = ["--chip", "esp32s3", "--port", port, "--baud", str(BAUD)]
            job.enter("Erasing")
            self._esptool(job, common + ["--after", "no-reset", "erase-region", hex(nvs_offset), hex(nvs_size)], len(release.parts), port)
            # Write order (firmware's interrupted-flash marker): bootloader and partition table first, then the settings record, then the rest of the software with the APP IMAGE LAST.
            # An interruption before the app leaves a record with no applied mark and no valid app, and the robot shows "Finish setup" on its next boot.
            job.enter("Writing settings")
            software = _v5(updater.esptool_command(release, port, BAUD))
            at = software.index("write-flash")
            head, flags = software[:at] + ["--after", "no-reset"], software[at : software.index(hex(release.parts[0]["offset"]))]
            app_offset = release.app_part()["offset"]
            early = [p for p in release.parts if p["offset"] < nvs_offset]
            late = [p for p in release.parts if p["offset"] >= nvs_offset and p["offset"] != app_offset]
            files = lambda parts: [x for p in parts for x in (hex(p["offset"]), str(release.folder / p["path"]))]  # noqa: E731
            if early:
                self._esptool(job, head + flags + files(early), len(early), port)
            self._esptool(job, common + ["--after", "no-reset", "write-flash", hex(nvs_offset), str(image)], 1, port)
            # Read the record back and compare it with what was meant to be written: a record that did not land must not look like a good install.
            written = image.read_bytes()
            back = workdir / "readback.bin"
            self._esptool(job, common + ["--after", "no-reset", "read-flash", hex(nvs_offset), hex(len(written)), str(back)], 1, port)
            if not back.is_file() or hashlib.sha256(back.read_bytes()).digest() != hashlib.sha256(written).digest():
                raise InstallError("write_failed")
            job.enter("Writing software")
            if late:
                self._esptool(job, head + flags + files(late), len(late) + 1, port)
            self._esptool(job, head + flags + files([release.app_part()]), 1, port)  # the app image is the very last write
            job.enter("Restarting")
            try:
                self._esptool(job, common + ["--after", "hard-reset", "chip-id"], 1, port)
            except InstallError:
                warning = "The robot's software is installed, but it did not restart by itself. Unplug the cable and plug it in again."
            shutil.rmtree(workdir, ignore_errors=True)  # the image holds K, the token and the Wi-Fi password: gone before the job waits for the robot
            workdir = None
            problem, paired = self._register(plan, device_id, release.version, legacy)
            warning = (warning + " " + problem).strip()
            if plan.pair is not None:
                plan.pair.clear()
            if paired and self._online is not None and self._call_tool is not None:
                warning = (warning + " " + self._after_flash(job, plan, device_id)).strip()
            else:
                self._promote(plan)  # nothing can watch for the robot here (no unit link): the record stands
        except _Canceled:
            stopped = True
            LOG.info("install job %s: canceled", job.id)
        except InstallError as error:
            failure = error
            LOG.warning("install job %s failed at %s: %s", job.id, job.stage, error.code)
        except Exception as error:  # never log the text: a tool error can quote the settings
            failure = InstallError("internal")
            LOG.warning("install job %s failed at %s: %s", job.id, job.stage, type(error).__name__)
        finally:
            self._drop_provisional(plan)  # still provisional means the robot never connected: no stale record stays
            plan.secret.clear()
            if plan.keep is not None:
                plan.keep.clear()
            if plan.pair is not None:
                plan.pair.clear()
            if workdir is not None:
                shutil.rmtree(workdir, ignore_errors=True)
            with self._watch_lock:
                self._seen.pop(plan.port, None)  # the robot restarts: look at it again
            self._write_job_log(job, plan, failure, warning, stopped)
            job.finish(error=failure, warning=warning, stopped=stopped)  # last: a poller that sees done also sees the folder gone

    def _after_flash(self, job: Job, plan: _Plan, device_id: str) -> str:
        """Wait for the robot to connect, install its character's face over the paired link, call ``self.adoption.finish``, end at ``Hello``.

        Returns a warning (the face did not install; the robot still finishes). Raises ``InstallError``: ``robot_not_seen`` (this attempt's pairing and
        record are removed, so a retry starts clean) or ``finish_failed`` (nothing is undone: the software, the pairing and the record stay)."""
        assert self._online is not None and self._call_tool is not None
        job.enter("Connecting")
        for attempt in range(self._appear_polls):
            job.check()
            try:
                seen = bool(self._online(device_id))
            except Exception as error:
                LOG.warning("install: looking for the robot failed: %s", type(error).__name__)
                seen = False
            if seen:
                self._promote(plan)
                break
            if attempt + 1 < self._appear_polls:
                self._sleep(APPEAR_POLL_SECONDS)
        else:
            pairing = self._pairing()
            asked = False
            try:
                asked = bool(pairing is not None and any(getattr(r, "device_id", "") == device_id for r in pairing.pending()))
                if self._records is not None:
                    self._records.forget(device_id)
            except Exception as error:
                LOG.warning("install: removing this attempt's record failed: %s", type(error).__name__)
            raise InstallError("robot_not_approved" if asked else "robot_not_seen")  # the provisional pairing is removed by the job's last step
        job.enter("Setting up")
        warning = ""
        if plan.kit_face and plan.kit_face != kit_faces.default_face()["id"] and self._apply_character is not None:
            try:
                applied = self._apply_character(device_id, plan.kit_face)
                if isinstance(applied, dict) and applied.get("message"):
                    warning = str(applied["message"])
            except Exception as error:  # never show the text: it can come from the robot
                LOG.warning("install: the face was not installed: %s", type(error).__name__)
                warning = "The robot is set up, but its face was not installed. Pick a face from the list on the Look page."
        try:
            reply = self._call_tool(device_id, FINISH_TOOL, {})
        except Exception as error:
            LOG.warning("install: %s failed: %s", FINISH_TOOL, type(error).__name__)
            raise InstallError("finish_failed") from None
        if not _is_true(reply):
            raise InstallError("finish_failed")
        job.enter("Hello")
        return warning

    LOG_KEEP = 5

    def _write_job_log(self, job: Job, plan: _Plan, failure: InstallError | None, warning: str, stopped: bool) -> None:
        """Keep a short plain record of each install in the private data folder (the last five), so a failed adoption can be read afterwards.
        It holds the mode, the port, the robot id, the version, the stages reached and the result code. Never a Wi-Fi name or password, a token, a key or a tool's own text."""
        directory = getattr(self._records, "directory", None)
        if directory is None:
            return
        try:
            logs = Path(directory) / "install-logs"
            logs.mkdir(parents=True, exist_ok=True)
            logs.chmod(0o700)
            result = failure.code if failure is not None else "canceled" if stopped else "ok"
            lines = [f"time {time.strftime('%Y-%m-%d %H:%M:%S')}", f"job {job.id}", f"mode {plan.mode}", f"port {plan.port}", f"robot {job.device_id or '-'}",
                     f"version {job.version or '-'}", f"stages {' > '.join(job.stages_seen)}", f"last_stage {job.stage}", f"result {result}"]
            if warning:
                lines.append(f"note {warning}")
            path = logs / f"job-{time.strftime('%Y%m%d-%H%M%S')}-{job.id[:6]}.log"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            path.chmod(0o600)
            for old in sorted(logs.glob("job-*.log"))[: -self.LOG_KEEP]:
                old.unlink(missing_ok=True)
        except OSError as error:
            LOG.warning("install: writing the job log failed: %s", type(error).__name__)

    def _promote(self, plan: _Plan) -> None:
        """The robot connected with its token: the provisional pairing record becomes final."""
        pairing = self._pairing()
        if pairing is not None and plan.prov is not None:
            pairing.end_provisional(plan.prov[0], keep=True)
            plan.prov = None

    def _drop_provisional(self, plan: _Plan) -> None:
        """A failed, canceled or timed out install leaves no pairing record of its own: the provisional one goes and the record it replaced comes back."""
        pairing = self._pairing()
        if pairing is not None and plan.prov is not None:
            try:
                pairing.end_provisional(plan.prov[0], keep=False, previous=plan.prov[1])
            except Exception as error:
                LOG.warning("install: removing the provisional pairing failed: %s", type(error).__name__)
            plan.prov = None

    def _check_robot(self, plan: _Plan) -> str:
        """Read the id of the robot on the cable and check it is the one the mode expects. Raises ``InstallError``; nothing has been written yet."""
        device_id, tail = self._read_chip(plan.port)
        if device_id is None:
            if plan.port not in {p["path"] for p in self._lister()}:
                raise InstallError("cable_out")
            raise InstallError(classify_failure(tail, "chip_unreadable"))
        if plan.mode == "rebuild" and device_id != plan.device_id:
            raise InstallError("wrong_robot")
        if plan.mode == "scratch" and plan.device_id and device_id != plan.device_id:
            raise InstallError("wrong_robot")
        if plan.mode == "new" and self._records is not None and self._records.get(device_id):
            raise InstallError("known_robot")
        return device_id

    def _register(self, plan: _Plan, device_id: str, version: str, legacy: bool) -> tuple[str, bool]:
        """After a good install: (From scratch) drop the old pairing and record, pre-pair the robot (the same K and the token's digest, under its id), save the
        record. LEGACY (``legacy``): expect the robot's first pairing request instead. Returns (a warning, whether the robot is pre-paired)."""
        problems: list[str] = []
        paired = False
        pairing = self._pairing()
        try:
            if plan.mode == "scratch":
                if pairing is not None and plan.prov is None:
                    pairing.revoke(device_id)
                if self._records is not None:
                    self._records.forget(device_id)
            if pairing is not None and legacy:
                pairing.expect_device(device_id, EXPECT_SECONDS)  # LEGACY: old firmware cannot hold K
            elif plan.prov is not None:
                paired = True  # the pre-paired record was stored before the flash; it is final once the robot is seen
        except Exception as error:
            LOG.warning("install: the pairing step failed: %s", type(error).__name__)
            problems.append("The robot is installed, but this computer could not save its pairing. Press Set up again from scratch.")
        if self._records is not None:
            try:
                self._records.save(
                    device_id,
                    name=plan.name,
                    name_index=plan.name_index,
                    character=plan.character,
                    lang=plan.lang,
                    brain=plan.brain,
                    away=plan.away,
                    ssids=plan.ssids,
                    host=plan.host,
                    version=version,
                    remember_wifi=plan.remember_wifi,
                )
                if plan.keep is not None:
                    self._records.remember_wifi(device_id, plan.keep.take())
                else:
                    self._records.forget_wifi(device_id)
            except Exception as error:
                LOG.warning("install: saving the record failed: %s", type(error).__name__)
                problems.append("The robot is installed, but this computer could not save its record, so Rebuild is not available for it.")
        return " ".join(problems), paired

    def _verified_copy(self, workdir: Path) -> updater.VerifiedRelease:
        """Copy the release files into the private folder and verify the copy, so the bytes checked are the bytes written."""
        source = self._source()
        if source is None:
            raise InstallError("no_release")
        if not source.is_dir():
            raise InstallError("release_refused", message=f"The release folder {source} does not exist.")
        target = workdir / "release"
        target.mkdir()
        for item in source.iterdir():
            if item.is_file():
                shutil.copyfile(item, target / item.name)
        return _load(target, self._key(), self._preset)

    def _build_settings(self, workdir: Path, image: Path, plan: _Plan, size: int, legacy: bool = False) -> None:
        csv_path = workdir / "provision.csv"
        taken = plan.secret.take()
        passwords, tskey = taken[:-1], taken[-1] if taken else ""
        pair = None if legacy else plan.pair
        extra: dict[str, Any] = {}
        if not legacy:  # LEGACY firmware knows none of these keys: it gets the old record
            mode = plan.route
            finish = plan.name_index is not None and bool(plan.lang) and mode is not None
            extra = {"pairkey": pair.key if pair else None, "mode": mode, "kit": kit_faces.kit_record_keys(plan.kit_face), "token": pair.token if pair and pair.token else "", "finish": finish}
        try:
            networks = list(zip(plan.ssids, passwords))
            validate_record(networks, plan.host, plan.name_index, plan.lang, plan.hub, tskey, **extra)
            fd = os.open(csv_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", newline="") as handle:
                rows = settings_rows(networks, plan.host, plan.name_index, plan.lang, plan.hub, tskey, **extra)
                csv.writer(handle).writerows(rows)
            rows, passwords, tskey, taken, networks, extra = [], (), "", (), [], {}
            try:
                self._nvs_builder(csv_path, image, size)
            except Exception:
                raise InstallError("settings_failed") from None
            finally:
                csv_path.unlink(missing_ok=True)  # the only file that holds the password in text is gone before esptool starts
        finally:
            passwords, tskey, taken, extra = (), "", (), {}

    def _esptool(self, job: Job, args: list[str], files: int, port: str = "") -> None:
        low, high = STAGE_RANGE[job.stage]
        state = {"file": 0}
        tail: collections.deque[str] = collections.deque(maxlen=40)

        def on_line(line: str) -> None:
            tail.append(line)
            if line.startswith("Compressed "):
                state["file"] = min(state["file"] + 1, files)
            match = _PERCENT.search(line) if "Writing" in line else None
            if match and state["file"]:
                done = (state["file"] - 1 + min(float(match.group(1)), 100.0) / 100.0) / max(files, 1)
                job.advance(low + (high - low) * done)

        code = self._runner(args, on_line)
        if code != 0:
            failure = classify_failure(tail)
            if port and port not in {p["path"] for p in self._lister()}:
                failure = "cable_out"  # the robot is no longer on the computer's port list: the cable came out
            raise InstallError("cable_out" if failure == "no_port" else failure)

    # routes

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """``rest`` is the path after /api/stackchan/install/. Returns (status, JSON payload). Errors carry ``error`` (the message) and ``fix``."""
        parts = [p for p in rest.split("/") if p]
        if method == "GET" and parts == ["ports"]:
            return 200, self.ports()
        if method == "GET" and parts == ["tailscale"]:
            return 200, tailnet_devices.devices(self._tailnet_runner)
        if method == "GET" and parts == ["wifi"]:
            return 200, self._scanner()
        if method == "POST" and parts == ["wifi-robot"]:
            return 200, self.robot_wifi(str(body.get("port") or ""))
        if method == "GET" and parts == ["release"]:
            return 200, self.release()
        if method == "GET" and parts == ["watch"]:
            return 200, self.watch()
        if method == "GET" and parts == ["records"]:
            return 200, {"robots": self.records_view()}
        if method == "POST" and len(parts) == 3 and parts[0] == "records":
            return self._record_call(parts[1].lower(), parts[2], body)
        if method == "POST" and parts == ["flash"]:
            remember = body.get("remember_wifi")
            try:
                job_id = self.start(
                    port=body.get("port", ""),
                    ssid=body.get("ssid") or "",
                    password=body.get("password"),
                    name=body.get("name") or "",
                    lang=body.get("lang") or None,
                    ssid2=body.get("ssid2") or "",
                    password2=body.get("password2"),
                    ssid3=body.get("ssid3") or "",
                    password3=body.get("password3"),
                    name_index=body.get("name_index"),
                    character=body.get("character") or "",
                    brain=body.get("brain") or "",
                    hub=body.get("hub") or "",
                    tskey=body.get("tskey") or "",
                    mode=body.get("mode") or "new",
                    device_id=body.get("device_id") or "",
                    confirm_erase=body.get("confirm_erase"),
                    remember_wifi=remember if isinstance(remember, bool) else None,
                    away=body.get("away"),
                    route=body.get("route"),
                    kit_face=body.get("kit_face") or "",
                    old_firmware=body.get("old_firmware"),
                )
            except InstallError as error:
                return (409 if error.code == "job_running" else 400), {"error": error.message, "fix": error.fix}
            return 200, {"job": job_id}
        if len(parts) >= 2 and parts[0] == "flash":
            unknown = {"error": "That install does not exist.", "fix": "Start the install again."}
            if method == "GET" and len(parts) == 2:
                view = self.status(parts[1])
                return (200, view) if view is not None else (404, unknown)
            if method == "POST" and len(parts) == 3 and parts[2] == "cancel":
                view = self.cancel(parts[1])
                return (200, view) if view is not None else (404, unknown)
        return 404, {"error": "not found"}

    def _record_call(self, device_id: str, action: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        unknown = {"error": "This computer has no record of that robot.", "fix": "Refresh the list of robots."}
        if action == "forget":
            return (200, {"forgotten": True}) if self.forget(device_id) else (404, unknown)
        if action == "remember":
            if body.get("remember_wifi") is not False:
                return 400, {
                    "error": "This computer can only stop remembering a Wi-Fi password here.",
                    "fix": "To remember it, tick the box on the install screen, where the password is typed.",
                }
            return (200, {"remember_wifi": False}) if self.unremember(device_id) else (404, unknown)
        return 404, {"error": "not found"}


def _release_is_legacy(release: updater.VerifiedRelease) -> bool:
    """LEGACY switch: the release's ``unit-version.json`` says ``"record_pairkey": false`` (its firmware does not read ``pairkey`` from the record). A missing or
    unreadable file, or any other value, means the firmware reads it."""
    try:
        data = json.loads((release.folder / "unit-version.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("record_pairkey") is False


def _is_true(reply: Any) -> bool:
    """The robot tool ``self.adoption.finish`` returns true. The voice server hands that back as ``True``; a wrapped answer says ``ok`` or ``result``."""
    if reply is True:
        return True
    if isinstance(reply, str):
        return reply.strip().lower() == "true"
    if isinstance(reply, dict) and not reply.get("error"):
        return reply.get("ok") is True or reply.get("result") is True
    return False


def _check_password(value: Any) -> None:
    if not isinstance(value, str) or not (value == "" or 8 <= len(value.encode()) <= 63) or _has_control(value):
        raise InstallError("bad_password")


def _has_control(value: str) -> bool:
    return any(ord(c) < 32 or ord(c) == 127 for c in value)


def _label(value: Any) -> str:
    # a character id or brain route name: at most 64 bytes, no line break
    return "" if value is None else _text(value, "bad_label", 0, 64)


def _text(value: Any, code: str, low: int, high: int) -> str:
    if not isinstance(value, str) or _has_control(value) or not low <= len(value.encode()) <= high:
        raise InstallError(code)
    return value


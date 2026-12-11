"""Nearby Wi-Fi networks for the install wizard, scanned on THIS computer only. Nothing is sent anywhere.

The robot's radio is 2.4 GHz only, so a network that exists only on 5 or 6 GHz is marked unavailable and, when it is the
computer's own network, the 2.4 GHz network of the same name family is suggested. Sources, in order: macOS ``system_profiler``
(its JSON lists the networks around, and the current one); the robot itself over the cable is the next source once the shipped
image has a scan tool (not wired yet). When nothing works the answer says why in one plain line and the page falls back to typing.
Placement: host. Upstream: none."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import Any

Runner = Callable[[Sequence[str]], str]

NO_RADIO = "This computer's Wi-Fi is off or missing, so it cannot list networks. Type the network name instead."
NO_PERMISSION = "This computer hides network names until Location Services allows it for this program. Type the network name instead."
NO_TOOL = "This computer cannot list Wi-Fi networks from here. Type the network name instead."
NOTHING = "No Wi-Fi networks were found. Press Refresh, or type the network name."
ONLY_5GHZ = "This robot can only join 2.4 GHz networks."


def _run(args: Sequence[str]) -> str:
    return subprocess.run(list(args), capture_output=True, text=True, timeout=25, check=False).stdout


def band_of(channel_text: str) -> str:
    """'157 (5GHz, 40MHz)' -> '5', '6 (2GHz, 20MHz)' -> '2.4', '1 (6GHz, 160MHz)' -> '6'."""
    match = re.search(r"\((\d(?:\.\d)?)\s*GHz", str(channel_text))
    if not match:
        return ""
    return {"2": "2.4", "2.4": "2.4", "5": "5", "6": "6"}.get(match.group(1), "")


def _rssi(text: str) -> int:
    match = re.search(r"(-\d{1,3})\s*dBm", str(text))
    return int(match.group(1)) if match else -100


def _secure(mode: str) -> bool:
    return "none" not in str(mode).lower() and bool(str(mode))


def parse_profiler(text: str) -> dict[str, Any]:
    """Read ``system_profiler SPAirPortDataType -json``. Returns {radio, redacted, entries[], current{ssid, band}}."""
    try:
        data = json.loads(text)
        interfaces = data["SPAirPortDataType"][0]["spairport_airport_interfaces"]
    except (ValueError, KeyError, IndexError, TypeError):
        return {"radio": False, "redacted": False, "entries": [], "current": {}}
    radio = False
    redacted = False
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    for card in interfaces:
        if not isinstance(card, dict):
            continue
        radio = radio or card.get("spairport_status_information") == "spairport_status_connected" or "spairport_current_network_information" in card
        cur = card.get("spairport_current_network_information")
        if isinstance(cur, dict) and cur.get("_name"):
            name = str(cur["_name"])
            redacted = redacted or name == "<redacted>"
            current = {"ssid": name, "band": band_of(cur.get("spairport_network_channel", ""))}
        for key in ("spairport_airport_other_local_wireless_networks", "spairport_airport_local_wireless_networks"):
            for net in card.get(key) or []:
                if not isinstance(net, dict):
                    continue
                name = str(net.get("_name", ""))
                redacted = redacted or name == "<redacted>"
                entries.append({"ssid": name, "band": band_of(net.get("spairport_network_channel", "")), "rssi": _rssi(net.get("spairport_signal_noise", "")),
                                "secure": _secure(net.get("spairport_security_mode", ""))})
    if entries or current:
        radio = True
    return {"radio": radio, "redacted": redacted, "entries": entries, "current": current}


def group(entries: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per network name, strongest first. ``ok`` is False when the network has no 2.4 GHz signal at all."""
    by_name: dict[str, dict[str, Any]] = {}
    for e in entries:
        name = e["ssid"]
        if not name or name == "<redacted>":
            continue
        row = by_name.setdefault(name, {"ssid": name, "rssi": -100, "secure": e["secure"], "bands": set()})
        row["bands"].add(e["band"])
        if e["band"] == "2.4":
            row["rssi24"] = max(row.get("rssi24", -100), e["rssi"])
        row["rssi"] = max(row["rssi"], e["rssi"])
        row["secure"] = row["secure"] or e["secure"]
    rows = []
    for row in by_name.values():
        ok = "2.4" in row["bands"] or "" in row["bands"]  # an unknown band is not held against a network
        strength = row.get("rssi24", row["rssi"]) if ok else row["rssi"]
        rows.append({"ssid": row["ssid"], "rssi": strength, "bars": bars(strength), "secure": row["secure"], "ok": ok, "bands": sorted(b for b in row["bands"] if b)})
    rows.sort(key=lambda r: (not r["ok"], -r["rssi"], r["ssid"].lower()))
    return rows


def bars(rssi: int) -> int:
    """0 to 4 bars from the signal strength in dBm."""
    return 4 if rssi >= -55 else 3 if rssi >= -65 else 2 if rssi >= -75 else 1 if rssi >= -85 else 0


def _stem(name: str) -> str:
    return re.sub(r"[\s_-]*(5\s*g(hz)?|2\.?4\s*g?(hz)?|5g|wifi5|ax)$", "", name, flags=re.I).strip().lower()


def suggest_24(current: str, rows: Sequence[dict[str, Any]]) -> str:
    """When the computer's network is 5 GHz only, the 2.4 GHz network of the same family ('Home-5G' -> 'Home'), or ''."""
    stem = _stem(current)
    for row in rows:
        if row["ok"] and row["ssid"] != current and stem and _stem(row["ssid"]) == stem:
            return row["ssid"]
    return ""


def scan(runner: Runner | None = None, *, platform: str | None = None) -> dict[str, Any]:
    """``{ok, source, networks[], current, current_ok, suggest, reason}``; never raises. ``reason`` is one plain line when ``ok`` is false."""
    run = runner or _run
    if (platform or sys.platform) != "darwin":
        return {"ok": False, "source": "", "networks": [], "current": "", "reason": NO_TOOL}
    try:
        parsed = parse_profiler(run(["system_profiler", "SPAirPortDataType", "-json"]))
    except (OSError, subprocess.SubprocessError):
        return {"ok": False, "source": "", "networks": [], "current": "", "reason": NO_TOOL}
    if parsed["redacted"] and not any(e["ssid"] not in ("", "<redacted>") for e in parsed["entries"]):
        return {"ok": False, "source": "computer", "networks": [], "current": "", "reason": NO_PERMISSION}
    if not parsed["radio"]:
        return {"ok": False, "source": "computer", "networks": [], "current": "", "reason": NO_RADIO}
    rows = group(parsed["entries"])
    current = parsed["current"].get("ssid", "")
    current = "" if current == "<redacted>" else current
    match = next((r for r in rows if r["ssid"] == current), None)
    cur_ok = bool(current) and (match["ok"] if match else parsed["current"].get("band", "") != "5" and parsed["current"].get("band", "") != "6")
    out: dict[str, Any] = {"ok": bool(rows) or bool(current), "source": "computer", "networks": rows, "current": current, "current_ok": cur_ok, "suggest": ""}
    if current and not cur_ok:
        out["suggest"] = suggest_24(current, rows)
    if not out["ok"]:
        out["reason"] = NOTHING
    return out

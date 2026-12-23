# Placement: body (this robot's own readings, handed to the shared pulse in maipai_bot_host.pulse).
"""What StackChan can say about itself for the shared pulse (spec RobotPulse).

The pulse logic (full on a change, a keepalive otherwise, the last gasp) lives in ``maipai_bot_host.pulse``. This file only
turns this robot's readings into the seam shapes. Every reader here is cheap: nothing asks the unit a question, because the
pulse reads its seams every two seconds. Battery and signal come from the records the check-in and the power panel
already keep. StackChan has no place memory and no dock, so it fills no place seam."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from maipai_bot_host.pulse import Seams

_ON_SIDE = frozenset({"left_side", "right_side", "upside_down", "side", "inverted"})


def power(reading: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The shared power record (``power_panel.reading``) as the pulse's power: source, level or decivolts, and a flag."""
    if not isinstance(reading, Mapping) or reading.get("state") not in ("plugged", "battery", "low"):
        return None
    out: dict[str, Any] = {"source": "plugged" if reading["state"] == "plugged" else "battery"}
    level, volts, urgent = reading.get("battery_level"), reading.get("volts"), reading.get("urgent_volts")
    if isinstance(level, (int, float)) and not isinstance(level, bool) and 0 <= level <= 1:
        out["level"] = int(round(level * 100))
    if isinstance(volts, (int, float)) and not isinstance(volts, bool) and volts > 0:
        out["decivolts"] = int(round(volts * 10))
    critical = out["source"] == "battery" and isinstance(volts, (int, float)) and isinstance(urgent, (int, float)) and volts <= urgent
    out["flag"] = "critical" if critical else "low" if reading["state"] == "low" else "ok"
    return out


def posture(pose: str | None, *, holding: bool = False, fallen: bool = False, not_upright: bool = False) -> str | None:
    """Upright, tilted, on its side or held, from the host's handling report and the unit's own reading."""
    if pose in _ON_SIDE or fallen:
        return "on_side"
    if holding:
        return "held"
    if pose == "tilted" or not_upright or (isinstance(pose, str) and pose != "upright"):
        return "tilted"
    return "upright" if pose == "upright" else None


def activity(*, connected: bool, resting: bool, in_turn: bool) -> str | None:
    if not connected:
        return None
    return "asleep" if resting else "talking" if in_turn else "awake"


def link(checkin: Mapping[str, Any] | None) -> dict[str, str] | None:
    """Signal class and path as the last check-in read them."""
    if not isinstance(checkin, Mapping):
        return None
    out = {key: checkin[name] for key, name in (("signal", "signal"), ("path", "link_path")) if isinstance(checkin.get(name), str)}
    return out or None


def health(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The shared health record as the pulse's verdict and the names of the checks that are not ok."""
    if not isinstance(record, Mapping) or record.get("state") not in ("ok", "warn", "failed"):
        return None
    failing = [c["name"] for c in record.get("checks") or () if isinstance(c, Mapping) and isinstance(c.get("name"), str) and c.get("state") in ("warn", "failed")]
    out: dict[str, Any] = {"state": "fail" if record["state"] == "failed" else record["state"]}
    if failing:
        out["failing"] = failing
    return out


def build(
    *,
    power_reading: Callable[[], Mapping[str, Any] | None],
    health_record: Callable[[], Mapping[str, Any] | None],
    last_checkin: Callable[[], Mapping[str, Any] | None],
    pose: Callable[[], str | None],
    holding: Callable[[], bool],
    fallen: Callable[[], bool],
    not_upright: Callable[[], bool],
    connected: Callable[[], bool],
    resting: Callable[[], bool],
    in_turn: Callable[[], bool],
    conditions: Callable[[], Any],
) -> Seams:
    """The seams for this robot, each reading the live value when the pulse asks."""
    return Seams(
        power=lambda: power(power_reading()),
        posture=lambda: posture(pose(), holding=holding(), fallen=fallen(), not_upright=not_upright()) if connected() else None,
        activity=lambda: activity(connected=connected(), resting=resting(), in_turn=in_turn()),
        link=lambda: link(last_checkin()) if connected() else None,
        health=lambda: health(health_record()),
        conditions=lambda: list(conditions() or ()) if connected() else None,
    )

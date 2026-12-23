# ruff: noqa: E501
"""The robot state frame this body sends to Home (``PUT /api/devices/me/state``), in the shape of the shared RobotState record.

Home uses it for the robot's card and to answer "how's your battery?" the same way for every bot. The power and health
records are the shared ones (``maipai_bot_host.power_panel.reading`` and ``health_record.record``), so this file only adds
what the body knows: what it is doing, whether it is muted, whether it follows a person, and its care mood. Only measured
things are sent; a part that is not known is left out, never filled in.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from maipai_bot_host import health_record, power_panel

TURN_ACTIVITIES = ("listening", "thinking", "speaking")
WATCH_LEVELS = ("off", "presence", "identify")


def activity(*, connected: bool, resting: bool, in_turn: bool, turn_state: str | None) -> str:
    """One of the shared activity words. A host with no unit connected is still starting; a resting unit sleeps."""
    if not connected:
        return "starting"
    if in_turn and turn_state in TURN_ACTIVITIES:
        return str(turn_state)
    if resting:
        return "sleeping"
    return "idle"


def build_frame(
    *,
    connected: bool,
    resting: bool,
    in_turn: bool,
    turn_state: str | None,
    muted: bool,
    tracking: bool,
    watch_level: str | None = None,
    mood: Mapping[str, Any] | None = None,
    app_version: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """The frame for one report. ``power`` and ``health`` come from the shared records; the flat battery fields follow them."""
    power = power_panel.reading(now=now)
    frame: dict[str, Any] = {
        "activity": activity(
            connected=connected, resting=resting, in_turn=in_turn, turn_state=turn_state
        ),
        "muted": bool(muted),
        "tracking": bool(tracking),
        "power": power,
        "health": health_record.record(now=now),
        "on_battery": {"plugged": False, "battery": True, "low": True}.get(power.get("state")),
        "battery_level": power.get("battery_level"),
    }
    if watch_level in WATCH_LEVELS:
        frame["watch_level"] = watch_level
    if isinstance(mood, Mapping) and isinstance(mood.get("level"), str):
        frame["mood"] = dict(mood)
    if app_version:
        frame["app_version"] = app_version
    return frame

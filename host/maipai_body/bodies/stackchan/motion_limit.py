"""The unit's movement limiter as the host sees it (firmware patch ML01).

The unit refuses or scales every servo target itself, at the one place they all pass. The host reads ``self.motion.status`` so
it does not keep asking for moves that would be refused, and so the settings page can say why the robot is moving gently:

- ``carried``: held or carried: no movement at all.
- ``orientation_limited``: the IMU says it is leaning (small slow moves only) or on its side, face down or upside down (no movement),
  or the orientation reading is missing or stale (gentle moves).
- ``usb_limited``: on a USB cable: half the excursion, gentler speed, no full dance. ("On USB the robot moves gently.")
- ``battery_limited``: the charge is low: it moves more gently as the battery runs low, and not at all under 8 percent.
- ``free``: no restriction beyond the servo's own limits.

The reading is cached for a few seconds; a unit without the tool counts as free (an older firmware limits nothing).
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass

from maipai_bot_host.hal.errors import NotSupported
from maipai_bot_host.motion_governor import CONDITIONS

logger = logging.getLogger("maipai_body.bodies.stackchan.motion_limit")

STATUS_TOOL = "self.motion.status"
SET_TOOL = "self.motion.set"
USB_CHOICES = ("limited", "off")
STATE_TTL_S = 5.0

# Plain words for the settings page and the log (English; the page has the Spanish).
HELP_EN = "On USB the robot moves gently; on battery it moves freely. It moves more gently as the battery runs low."
STATE_WORDS_EN = {
    "free": "Moving freely.",
    "usb_limited": "Moving gently because it is on USB.",
    "battery_limited": "Moving gently because the battery is low.",
    "carried": "Not moving because it is held or carried.",
    "orientation_limited": "Moving carefully because it is not standing upright.",
}


@dataclass(frozen=True)
class MotionState:
    state: str = "free"
    scale: int = 100
    speed_cap: int = 1000
    dance_max: int = 4
    battery_band: str = "none"
    usb_limit: str = "limited"
    refused_count: int = 0
    orientation: str = "upright"  # upright, tilted, side, inverted or unknown
    tilt_deg: int = 0

    @property
    def hold(self) -> bool:
        """No movement at all (carried, or the battery hold)."""
        return self.scale == 0

    @property
    def not_upright(self) -> bool:
        """The unit is leaning, on its side or upside down (a missing reading is not counted: it only limits)."""
        return self.orientation in ("tilted", "side", "inverted")

    @property
    def dances_ok(self) -> bool:
        return self.dance_max > 0

    @property
    def why(self) -> str:
        return STATE_WORDS_EN.get(self.state, "")


FREE = MotionState()

# Every word the unit's limiter can say (firmware patch ML01: mml_state_name, the orientation names and mml_band_name).
# A test reads the patch and fails when the firmware says a word this list does not have.
STATES = ("free", "usb_limited", "battery_limited", "carried", "orientation_limited")
ORIENTATIONS = ("upright", "tilted", "side", "inverted", "unknown")
BATTERY_BANDS = ("none", "mild", "limited", "minimal", "hold")
# Limits with no shared name stay body-only reasons: a USB cable, and an orientation reading that is missing or stale.
BODY_ONLY = {"usb_limited": "on a USB cable", "orientation_unknown": "the orientation reading is missing"}


def conditions(state: MotionState) -> dict[str, float]:
    """The limiter's reading under the shared motion condition names, each with its speed scale from 0 (hold) to 1.

    The names are ``maipai_bot_host.motion_governor.CONDITIONS``, the one list every bot uses, so both bots give the same
    reason for slow or stopped motors. The unit stays the limiter; this only translates what ``self.motion.status`` says.
    The scale is the unit's own when that condition is the one limiting now, else the shared default for the name."""
    scale = max(0.0, min(1.0, state.scale / 100.0))
    found: dict[str, float] = {}
    if state.state == "carried":
        found["held"] = 0.0
    if state.orientation in ("side", "inverted"):
        found["fallen"] = 0.0
    elif state.orientation == "tilted":
        found["leaning"] = scale if state.state == "orientation_limited" else CONDITIONS["leaning"]
    if state.battery_band == "hold":
        found["critical_battery"] = 0.0
    elif state.battery_band in ("mild", "limited", "minimal"):
        found["low_battery"] = scale if state.state == "battery_limited" else CONDITIONS["low_battery"]
    return {name: found[name] for name in CONDITIONS if name in found}


def body_only_reason(state: MotionState) -> str:
    """The limit that has no shared name, in plain words ("" when there is none)."""
    if state.state == "usb_limited":
        return BODY_ONLY["usb_limited"]
    if state.state == "orientation_limited" and state.orientation == "unknown":
        return BODY_ONLY["orientation_unknown"]
    return ""


def parse_status(raw: object) -> MotionState:
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except ValueError:
            return FREE
    if not isinstance(data, dict) or data.get("ok") is False:
        return FREE
    state = data.get("state")
    if state not in STATE_WORDS_EN:
        return FREE

    def number(key: str, default: int) -> int:
        value = data.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) else default

    return MotionState(
        state=state,
        scale=number("scale", 100),
        speed_cap=number("speed_cap", 1000),
        dance_max=number("dance_max", 4),
        battery_band=str(data.get("battery_band", "none")),
        usb_limit=str(data.get("usb_limit", "limited")),
        refused_count=number("refused_count", 0),
        orientation=str(data.get("orientation", "upright")),
        tilt_deg=number("tilt_deg", 0),
    )


class MotionLimit:
    """Reads the unit's limiter state (cached) and sets the USB choice."""

    def __init__(
        self, call: Callable[[str, dict], object], *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._call = call
        self._clock = clock
        self._state = FREE
        self._at = float("-inf")
        self._unsupported = False
        self._last_logged = ""
        self._usb_applied = False

    @property
    def unsupported(self) -> bool:
        return self._unsupported

    def last(self) -> MotionState:
        """The last reading, without asking the unit: for a reader that runs every few seconds (the pulse)."""
        return self._state

    def state(self, *, fresh: bool = False) -> MotionState:
        now = self._clock()
        if self._unsupported or (not fresh and now - self._at < STATE_TTL_S):
            return self._state
        self._at = now
        try:
            self._state = parse_status(self._call(STATUS_TOOL, {}))
        except NotSupported:
            self._unsupported = True
            self._state = FREE
            logger.info("StackChan firmware has no movement limiter; the host treats it as free")
        except Exception:
            logger.debug("StackChan movement status call failed", exc_info=True)
            return self._state  # keep the last reading; the unit refuses on its own either way
        self._apply_usb_choice()
        key = f"{self._state.state}/{self._state.orientation}"
        if key != self._last_logged:
            self._last_logged = key
            shared = conditions(self._state)
            logger.info(
                "StackChan movement: %s (%s); conditions %s; orientation %s, tilt %d deg, scale %d, dance steps %d",
                self._state.state,
                self._state.why or "no limit",
                ", ".join(f"{name} {scale:g}" for name, scale in shared.items()) or body_only_reason(self._state) or "none",
                self._state.orientation,
                self._state.tilt_deg,
                self._state.scale,
                self._state.dance_max,
            )
        return self._state

    def _apply_usb_choice(self) -> None:
        """Once per run: MAIPAI_STACKCHAN_USB_LIMIT=off lifts the unit's USB limit (saved on the unit, so a back-port
        supply is not held to half strength). Unset or limited changes nothing."""
        if self._usb_applied or os.environ.get("MAIPAI_STACKCHAN_USB_LIMIT", "").strip().lower() != "off":
            return
        self._usb_applied = True
        if self._state.usb_limit == "off":
            return
        try:
            self._call(SET_TOOL, {"usb_limit": "off"})
            self._state = parse_status(self._call(STATUS_TOOL, {}))
            logger.info("StackChan USB movement limit lifted (MAIPAI_STACKCHAN_USB_LIMIT=off)")
        except Exception:
            self._usb_applied = False  # try again at the next reading
            logger.warning("StackChan could not lift the USB limit; it stays limited. Reconnect the unit and retry.", exc_info=True)

    def conditions(self) -> dict[str, float]:
        """The cached reading under the shared motion condition names (see ``conditions``)."""
        return conditions(self.state())

    def set_usb(self, choice: str) -> bool:
        if choice not in USB_CHOICES:
            raise ValueError("The USB choice is limited or off.")
        try:
            self._call(SET_TOOL, {"usb_limit": choice})
        except NotSupported:
            return False
        self.state(fresh=True)
        return True


__all__ = ["FREE", "HELP_EN", "MotionLimit", "MotionState", "STATE_WORDS_EN", "parse_status"]

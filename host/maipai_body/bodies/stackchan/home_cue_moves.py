# ruff: noqa: E501
"""Home's silent body cues on StackChan: ``notice`` is a quick look up at the speaker and back, ``offer`` leans the head in and holds.

Home raises at most one cue in a turn and sends it on the turn stream (``maipai_bot_host.presence.body_cues`` reads it and
keeps the gap between cues). This module is only the body's part: the two small head moves, made through the callbacks the
behavior gives it, so the head gate decides whether the head may move at all. StackChan has no microphone array, so a cue
with no bearing is a small move in place; when Home does send a bearing the head turns toward it. Nothing is kept.
Placement: body (this robot's head). The numbers are starting values, not yet seen on a unit.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable
from typing import Any

from maipai_bot_host.presence.body_cues import NOTICE_HOLD_S, OFFER_HOLD_S, CueGate

logger = logging.getLogger("maipai_body.home_cues")

NOTICE_PITCH_DEG = 6.0  # the look up of a notice
OFFER_PITCH_DEG = 10.0  # the lean in of an offer
MOVE_S = 0.5  # time for each small move: smooth, never a snap
MAX_YAW_DEG = 45.0  # the furthest a cue turns the head toward a bearing


class HomeCueMoves:
    """``pose_deg`` is where the head points, (yaw, pitch up) in degrees, yaw positive to the robot's right as this body
    counts it. ``turn(yaw, pitch, seconds)`` moves the head and says whether it did."""

    def __init__(
        self,
        *,
        pose_deg: Callable[[], tuple[float, float]],
        turn: Callable[[float, float, float], bool],
        clock: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], object] | None = None,
        wait: Callable[[float], bool] | None = None,
    ) -> None:
        self._pose_deg, self._turn, self._clock = pose_deg, turn, clock
        self._spawn = spawn or self._thread
        self._relax = threading.Event()
        self._wait = wait or self._relax.wait
        self._moving = threading.Event()
        self._gate = CueGate()
        self.played: list[str] = []

    @staticmethod
    def _thread(run: Callable[[], None]) -> None:
        threading.Thread(target=run, name="stackchan-home-cue", daemon=True).start()

    @property
    def busy(self) -> bool:
        return self._moving.is_set()

    def play(self, cue: Any) -> str | None:
        """Play one cue from Home. None when it started, else the short reason it did not."""
        name = getattr(cue, "name", None)
        reason = self._gate.allow(str(name), self._clock(), busy=self.busy)
        if reason:
            return reason
        if name == "relax":
            self._relax.set()  # the held offer ends now; its own thread brings the head back
            return None
        yaw, pitch = self._pose_deg()
        bearing = getattr(cue, "bearing_rad", None)
        # Home counts a bearing positive to the robot's left; this body counts yaw positive to its right.
        to_yaw = yaw if bearing is None else max(-MAX_YAW_DEG, min(MAX_YAW_DEG, -math.degrees(bearing)))
        lift, hold = (NOTICE_PITCH_DEG, NOTICE_HOLD_S) if name == "notice" else (OFFER_PITCH_DEG, OFFER_HOLD_S)
        self._relax.clear()
        self._moving.set()
        if not self._turn(to_yaw, pitch + lift, MOVE_S):
            self._moving.clear()
            self._gate.last_start, self._gate.offered = None, False  # nothing moved, so the gap does not start
            return "the head may not move now"
        self.played.append(str(name))
        self._spawn(lambda: self._back(yaw, pitch, hold))
        return None

    def _back(self, yaw: float, pitch: float, hold: float) -> None:
        try:
            self._wait(MOVE_S + hold)  # a relax ends the wait early; either way the head goes back
            self._turn(yaw, pitch, MOVE_S)
        finally:
            self._gate.offered = False
            self._moving.clear()

# ruff: noqa: E501
"""HUM-84 on StackChan: glance where a person keeps looking, then look back at them.

The shared runner decides (``maipai_bot_host.presence.shared_look_runner``: a held look to one side, at most four reads a
second, rarely twice the same way). This module is only the body's part: it hands the runner the faces the host detector
found, turns the head 30 degrees that way through the callbacks the behavior gives it, holds for a second, sends Home one
scene picture tagged with the direction (only while the camera setting is continual) and turns back.

Off until Home turns on ``robot.follow_gaze``. The head moves only when the head gate allows an ambient move, so the idle
level, charging, night and a running turn all keep it still. Nothing is kept or written down.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from maipai_bot_host.presence.shared_look_runner import FollowGazeSettings, SharedLookRunner

logger = logging.getLogger("maipai_body.shared_look")

DEG_PER_S = 60.0  # speed of the glance turn: smooth, never a snap
MIN_MOVE_S = 0.8
HOLD_S = 1.0  # how long the head stays on what they look at
SETTLE_S = 0.3  # after the head arrives, before the picture is taken


class SharedLookGlance:
    """The StackChan seam of the shared look.

    ``pose_deg`` is where the head points, (yaw, pitch up) in degrees with yaw positive to the robot's right, as the rest
    of this body counts it. ``blocked`` gives the reason the head must stay ("" when free). ``turn(yaw, pitch, seconds)``
    moves the head and says whether it did. ``picture(bearing)`` sends Home the tagged picture; the bearing is positive
    to the robot's left, as Home expects.
    """

    def __init__(
        self,
        *,
        pose_deg: Callable[[], tuple[float, float]],
        blocked: Callable[[], str],
        turn: Callable[[float, float, float], bool],
        picture: Callable[[float], object] | None = None,
        clock: Callable[[], float] = time.monotonic,
        runner: Any = None,
        spawn: Callable[[Callable[[], None]], object] | None = None,
        wait: Callable[[float], bool] | None = None,
    ) -> None:
        self._pose_deg, self._blocked, self._turn, self._picture = pose_deg, blocked, turn, picture
        self._clock = clock
        self._runner = runner
        self._spawn = spawn or self._thread
        self._stop = threading.Event()
        self._wait = wait or self._stop.wait
        self._glancing = threading.Event()
        self.settings = FollowGazeSettings()
        self.on = False
        self.send_picture = False
        self.glances = 0

    @staticmethod
    def _thread(run: Callable[[], None]) -> None:
        threading.Thread(target=run, name="stackchan-shared-look", daemon=True).start()

    def apply_settings(self, values: Mapping[str, Any]) -> None:
        """What Home said: ``robot.follow_gaze``, ``robot.vision`` and the quiet hours."""
        state = self.settings.apply(values)
        if state is None:
            return
        if state["on"] != self.on:
            logger.info("StackChan shared look is %s", "on" if state["on"] else "off")
        self.on, self.send_picture = state["on"], state["picture"]
        if not self.on:
            self.stop()

    @property
    def busy(self) -> bool:
        """True from the start of a glance until the head is back: the face follow must leave the head alone."""
        return self._glancing.is_set()

    def stop(self) -> None:
        """End a glance at once (a touch, a turn starting); the head stays and the usual settle brings it back."""
        self._stop.set()

    def see(self, faces: Sequence[Any], width: float) -> float | None:
        """One camera look. Returns the bearing (degrees, positive left) a glance started to, else None."""
        if not self.on:
            return None
        if self._runner is None:
            self._runner = SharedLookRunner(self)
        now = self._clock()
        yaw, pitch = self._pose_deg()
        free = not self.busy and not self._blocked() and not self.settings.quiet_now()
        return self._runner.step(now, faces, width, (-yaw, pitch), free=free)

    def start(self, cue: str, yaw: float, aim: Sequence[float], now: float) -> str | None:
        """The runner asks for the glance. None when it began, else the reason it did not."""
        if self.busy:
            return "busy"
        reason = self._blocked()
        if reason:
            return reason
        seconds = max(MIN_MOVE_S, abs(yaw - aim[0]) / DEG_PER_S)
        self._stop.clear()
        self._glancing.set()
        if not self._turn(-yaw, aim[1], seconds):
            self._glancing.clear()
            return "the head may not move now"
        self.glances += 1
        self._spawn(lambda: self._finish(yaw, aim, seconds))
        return None

    def _finish(self, yaw: float, aim: Sequence[float], seconds: float) -> None:
        try:
            if self._wait(seconds + SETTLE_S):
                return
            if self.send_picture and self._picture is not None:
                try:
                    self._picture(yaw)
                except Exception as exc:
                    logger.warning(
                        "StackChan could not send Home the picture of where the person looked (%s). "
                        "It tries again at the next glance; check that Home is reachable if this repeats.",
                        type(exc).__name__,
                    )
            if self._wait(max(0.0, HOLD_S - SETTLE_S)):
                return
            if not self._blocked():
                self._turn(-aim[0], aim[1], seconds)
                self._wait(seconds)
        finally:
            self._glancing.clear()


def bearing_param(bearing_deg: float) -> int:
    """The bearing as Home's route takes it: a whole number from -180 to 180, positive to the robot's left."""
    return int(max(-180.0, min(180.0, math.floor(bearing_deg + 0.5))))

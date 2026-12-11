"""Where StackChan's head rests (the "home" pose) when nothing is asking it to look elsewhere.

Idle, listening and the end of every turn start from here, so the robot never freezes at a odd
angle after a glance. Pure and clock-injected. Angles are degrees in the same frame as
``follow_pose_degrees``: yaw positive to the right, pitch UP from level.

Two homes: the person who last spoke (their bearing, remembered for ``SPEAKER_TTL_S``), else a
fixed default: straight ahead, tilted slightly up like someone about to listen. Both are
UNMEASURED starting values; the owner can tune them once seen on the unit.
"""

from __future__ import annotations

import time
from collections.abc import Callable

DEFAULT_YAW_DEG = 0.0
DEFAULT_PITCH_DEG = 10.0  # up from level: the default home looks slightly up, not at the floor
SPEAKER_TTL_S = 600.0  # the speaker's bearing stays home this long after the last time they spoke
MAX_YAW_DEG = 40.0  # a remembered bearing never sends the head further than this
MIN_SPEAKER_PITCH_DEG = 2.0  # a speaker's home never tilts below this
MAX_PITCH_DEG = 12.0


class HomePose:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._speaker: tuple[float, float, float] | None = None  # yaw, pitch, when

    def note_speaker(self, yaw_deg: float, pitch_deg: float = DEFAULT_PITCH_DEG) -> None:
        """Someone spoke from this bearing (where the head turned to face them)."""
        yaw = max(-MAX_YAW_DEG, min(MAX_YAW_DEG, yaw_deg))
        pitch = max(MIN_SPEAKER_PITCH_DEG, min(MAX_PITCH_DEG, pitch_deg))
        self._speaker = (yaw, pitch, self._clock())

    def forget_speaker(self) -> None:
        self._speaker = None

    def source(self) -> str:
        return "speaker" if self._fresh() else "default"

    def target(self) -> tuple[float, float]:
        """(yaw, pitch up from level) in degrees the head should rest at now."""
        if self._fresh():
            assert self._speaker is not None
            return self._speaker[0], self._speaker[1]
        return DEFAULT_YAW_DEG, DEFAULT_PITCH_DEG

    def _fresh(self) -> bool:
        return self._speaker is not None and self._clock() - self._speaker[2] <= SPEAKER_TTL_S

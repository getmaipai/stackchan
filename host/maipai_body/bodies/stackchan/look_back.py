"""HUM-96: notice a person facing the StackChan, aim at them and ask for one nod.

The shared ``MutualGaze`` decides; this adapter only turns the detector's five
landmarks into head direction (``head_pose``, not eye tracking) and hands the
head follow a place to point. StackChan has no head roll, so it only nods.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Callable, Sequence

from maipai_bot_host.presence.look_feed import CAMERA_HFOV_RAD
from maipai_bot_host.presence.mutual_gaze import FacingFace, MutualGaze
from maipai_bot_host.vision.head_pose import head_pose
from maipai_bot_host.vision.landmarks import FiveLandmarks

# The glance aside moves the aim this far, as a share of the picture width.
_ASIDE = 0.25


class LookBack:
    def __init__(
        self,
        *,
        enabled: Callable[[], bool],
        blocked: Callable[[], bool],
        clock: Callable[[], float] = time.monotonic,
        rng: random.Random | None = None,
    ) -> None:
        self._enabled = enabled
        self._blocked = blocked
        self._clock = clock
        self._mutual = MutualGaze(rng=rng, can_tilt=False)
        self._nod = False

    def see(self, faces: Sequence[FiveLandmarks], width: int, height: int) -> tuple[float, float] | None:
        """One camera look. Returns where to aim (frame shares), or None to follow as usual."""
        if not self._enabled():
            self._mutual.reset()
            self._nod = False
            return None
        facing = []
        for face in faces:
            if getattr(face, "right_mouth", None) is None or getattr(face, "left_mouth", None) is None:
                continue
            points = FiveLandmarks(face.bbox, face.right_eye, face.left_eye, face.nose, face.right_mouth, face.left_mouth)
            pose = head_pose(points, width, height, math.degrees(CAMERA_HFOV_RAD))
            if pose is None:
                continue
            x, y, w, h = face.bbox
            facing.append(
                FacingFace(
                    x=(2 * x + w) / width - 1.0,
                    y=(2 * y + h) / height - 1.0,
                    yaw_deg=pose.yaw_deg,
                    pitch_deg=pose.pitch_deg,
                    size=w / width,
                )
            )
        state = self._mutual.update(self._clock(), facing, blocked=self._blocked())
        self._nod = self._nod or state.acknowledge is not None
        if state.target is None:
            return None
        aim_x = (state.target.x + 1.0) / 2.0
        if state.away:
            aim_x += _ASIDE if aim_x < 0.5 else -_ASIDE
        return aim_x, (state.target.y + 1.0) / 2.0

    def take_nod(self) -> bool:
        """True once, when a new look earned its acknowledgment."""
        nod, self._nod = self._nod, False
        return nod

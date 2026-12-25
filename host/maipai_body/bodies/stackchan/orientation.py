"""How the robot reacts when its orientation changes.

The unit reports a gravity axis. This module maps that axis to a pose and lets the caller
translate the pose into the unit's face, screen rotation and motion controls.
"""

from __future__ import annotations

import logging
import math
import random
import time
from collections import deque
from collections.abc import Callable, Mapping

from maipai_bot_host import seams as _seams
from maipai_bot_host.hal.seam import ImuReading
from maipai_bot_host.presence.handling import UPRIGHT_TILT_DEG, HandlingMonitor, HandlingReport, Posture, to_body_frame

logger = logging.getLogger("maipai_body.bodies.stackchan.orientation")

POSES = ("upright", "left_side", "right_side", "upside_down", "face_down", "on_back")
# Measured 2026-10-22: an accelerometer reads +1 g along the axis that points UP, and the unit
# standing normally reads axis +y, so +y is upright and -y is upside down.
AXIS_POSES: dict[str, str] = {
    "+y": "upright",
    "-y": "upside_down",
    "+x": "right_side",  # measured 2026-10-22: the robot's own right ear down reads +x
    "-x": "left_side",
    "-z": "face_down",
    "+z": "on_back",
}
FACE_FOR_POSE = {
    "upright": "neutral",
    "left_side": "worried",
    "right_side": "worried",
    "upside_down": "shocked",
    "face_down": "sleepy",
    "on_back": "sleepy",
}
LINE_GAP_S = 120.0
POSE_CHANGE_GAP_S = 2.0  # only a flurry of tilts is thinned out; every settled pose gets its line
FACE_REFRESH_S = 5.0
# Off since 2026-10-22: after the screen was flipped the unit's screen-locked tool calls (LEDs,
# head, events) timed out and the face froze, which fits the panel mirror command racing the
# display transfer. The face and the lines still follow the pose; the flip returns once the
# firmware does it safely (a separate patch).
SCREEN_ROTATION_ENABLED = False
# The unit keeps a 180 degree rotation for 150 s unless told again (so it cannot stay flipped
# when the host goes away); ask again this often while upside down.
ROTATION_REFRESH_S = 60.0
# After the unit is upright again its light sensor and camera may still be settling: they are
# ignored for this long (night mode must not start from a sensor that was just covered).
SENSOR_SETTLE_S = 30.0
_seams.set_sensor_settle_s(SENSOR_SETTLE_S)  # the shared run loop ignores light and camera for this long after a set down
# The unit's accelerometer is in the HEAD: tilting the head up turns the whole gravity vector, so a
# steep look up read as "on its back" (live log 2026-11-13 09:53:06 and 09:42:49: a look-around to
# 22 degrees up, axis +z, a joke about the ceiling, then a listen nobody asked for). Every number
# that guards against it is here.
HEAD_SETTLE_S = 4.0  # an orientation CHANGE within this long of a head move of our own is ignored
HEAD_PITCH_LIMIT_DEG = 25.0  # and while the head is tilted up more than this (up from level)
HEAD_LINE_QUIET_S = 10.0  # no orientation line within this long of a head move of our own
# The unit sends one reading per pose change and one a minute, and the tick replays it as steady. So one
# reading must not decide a fall when the head alone could explain it (owner, 2026-12-25: an upright robot
# said it had tipped over; a level unit already reads about 34 degrees off against the 45 degree limit).
# A reading that is level again with the head this much further up or down than we believe is in doubt:
# it counts only when a second real reading, at least CONFIRM_AFTER_S later, says the same.
HEAD_DOUBT_DEG = 30.0
CONFIRM_AFTER_S = 20.0

LINE_POOLS = {
    "left_side": (
        "Whoa, I have fallen and I cannot get up! Ha ha!",
        "Sideways! Is the room tilted or is it me? Hehe.",
        "I am officially a lazy robot. Hello from the couch.",
        "Plot twist: the world is on its side now.",
        "Help, I am a very small, very cute log.",
        "Tilt! I always wanted to see the wall properly.",
        "Ooh, a sideways view. Everything is a slide!",
        "I am not stuck, I am resting my whole body. Ha!",
        "Careful, I might roll. Hehe.",
        "Left side down. Right side up. Math is hard.",
    ),
    "right_side": (
        "Timber! Ha ha, that was me.",
        "Sideways again! I am getting good at this. Hehe.",
        "Nobody panic, I am just horizontal.",
        "The floor has moved to my side. Rude, but fine.",
        "I am a robot on a nap break. Shh.",
        "Look, I can see all the way across the table!",
        "Whoa, whoa, whoa. Okay. Cozy. I live here now.",
        "Is this what lying on a beach feels like? Ha!",
        "Help! I tipped over and I am enjoying it. Hehe.",
        "Right side down. Left side up. Still adorable.",
    ),
    "upside_down": (
        "Everything is upside down! I feel like a bat. Hehe.",
        "Sloth mode on. Hanging around, as one does. Ha!",
        "Wheee, rollercoaster! Please keep your arms inside the robot.",
        "All the blood is rushing to my head. Wait, do I have blood? Ha ha!",
        "Hello, ceiling lovers. The floor is up there now.",
        "Is it just me, or is gravity being weird today?",
        "Upside down is the new right side up. Hehe.",
        "I should have worn a belt. Oh wait, I have no pants. Ha!",
        "I see the world differently now. Mostly the ceiling.",
        "Loop the loop! Somebody call a pilot. Ha ha!",
    ),
    "face_down": (
        "Hello, floor. I cannot see anything, it is snack time down here. Hehe.",
        "Mmf. Mmf mmf. Sorry, face in the table.",
        "It is very dark down here. Is anyone there? Ha!",
        "Face down, tail up. Wait, I do not have a tail.",
        "I am hiding. You cannot see me. Hehe, I cannot see you either.",
        "Taking a face-first nap. Wake me for treats.",
        "Nose to the table. We are best friends now. Ha ha!",
        "Oops, I am doing the face plant of shame.",
        "Everything smells like desk. Not bad, really.",
        "Lights out! Somebody please flip me. Hehe.",
    ),
    "on_back": (
        "Now I am looking at the ceiling. It is very white. Ha!",
        "Lying back. Just a robot staring at the sky. Hehe.",
        "Ahh, a nice long stare at the ceiling.",
        "I am a turtle on its back. Help! Hehe, just kidding, mostly.",
        "Watching clouds, indoor edition.",
        "Sunbathing time. Somebody bring me a tiny umbrella drink.",
        "Look at me, lying back like I own the place. Ha ha!",
        "Ceiling, we meet again. You are still plain.",
        "Whoops, I did a backflip. Almost. Hehe.",
        "I am a very relaxed robot. Do not mind me.",
    ),
    "upright": (
        "Ah, that is better!",
        "Whew, the room is the right way up again.",
        "Back on my feet. I missed them.",
        "Phew! Gravity and I are friends again.",
        "All level. I can think straight now.",
        "That was fun. Let us keep the floor down there.",
        "Upright again. My ears say thank you.",
        "There we go. Much less ceiling.",
        "Standing tall, as a robot should.",
        "Back to normal. Did anyone get a picture?",
    ),
}
RECENT_LINES = 10  # a line is not repeated within the last this many spoken, across all poses


def pose_for_axis(axis: str | None) -> str | None:
    """Return the calibrated pose for an axis, or None when it is unknown."""
    return AXIS_POSES.get(axis) if isinstance(axis, str) else None


# MOVE-HANDLE-01: the unit reports its pull in milli-g along its own axes (x: the robot's left, y: up,
# z: out of the screen; an accelerometer reads +1 g along the axis that points up, measured
# 2026-10-22). The shared handling module reads x forward, y left, z up, so (gx, gy, gz) -> (gz, gx, gy).
# Both frames are right-handed (forward x left = up).
_MILLI_G_TO_M_S2 = 9.80665 / 1000.0
POSTURE_POSES = {
    Posture.UPRIGHT: "upright",
    Posture.ON_LEFT_SIDE: "left_side",
    Posture.ON_RIGHT_SIDE: "right_side",
    Posture.UPSIDE_DOWN: "upside_down",
    Posture.FACE_DOWN: "face_down",
    Posture.ON_BACK: "on_back",
}
HELP_LINES = (
    "I have fallen and I cannot get up. Please help me.",
    "Help, I am down and I cannot get back up. Could someone stand me up?",
    "I tipped over and I am stuck. Please set me upright.",
)


def imu_reading_from_event(extra: Mapping[str, object]) -> ImuReading | None:
    """The unit's orientation event as a shared-frame reading, or None when it carries no pull."""
    values = [extra.get(key) for key in ("gx", "gy", "gz")]
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
        return None
    gx, gy, gz = (float(v) * _MILLI_G_TO_M_S2 for v in values)  # type: ignore[arg-type]
    return ImuReading(
        accelerometer=(gz, gx, gy),
        gyroscope=(0.0, 0.0, 0.0),
        quaternion=(1.0, 0.0, 0.0, 0.0),
        temperature_c=0.0,
    )


def _leaning(reading: ImuReading, rpy: tuple[float, float, float]) -> bool:
    """True when the body is past the shared upright limit, with the head taken to be at ``rpy``."""
    ax, ay, az = to_body_frame(reading, rpy).accelerometer
    size = math.sqrt(ax * ax + ay * ay + az * az)
    return size > 0.0 and math.degrees(math.acos(max(-1.0, min(1.0, az / size)))) >= UPRIGHT_TILT_DEG


def handling_head_rpy(pitch_up_deg: float, yaw_deg: float) -> tuple[float, float, float]:
    """The head's (roll, pitch, yaw) in the shared frame, in radians. The tracker counts pitch up from
    level and yaw with left negative; the shared frame has pitch positive nose down and yaw positive left."""
    return (0.0, -math.radians(pitch_up_deg), -math.radians(yaw_deg))


class OrientationReactions:
    """Decides what the robot shows and says; the callables do it."""

    def __init__(
        self,
        *,
        face: Callable[[str], object],
        say: Callable[[str], bool],
        rotate: Callable[[int], object],
        hold_motion: Callable[[bool], object],
        quiet: Callable[[], bool | str] = lambda: False,
        busy: Callable[[], bool] = lambda: False,
        resting: Callable[[], bool] = lambda: False,
        clock: Callable[[], float] = time.monotonic,
        rng: random.Random | None = None,
        head_pitch_deg: Callable[[], float] = lambda: 0.0,
        head_moved_ago: Callable[[], float | None] = lambda: None,
        head_yaw_deg: Callable[[], float] = lambda: 0.0,
        missed: Callable[[str, str, float], object] | None = None,
        on_set_down: Callable[[], object] | None = None,
    ) -> None:
        self._on_set_down = on_set_down  # MOVE-SCENE-05: the re-check after handling
        self._head_pitch_deg = head_pitch_deg
        self._head_yaw_deg = head_yaw_deg
        self._monitor = HandlingMonitor()
        self._last_reading: ImuReading | None = None
        self._last_reading_rpy: tuple[float, float, float] | None = None
        self._report = HandlingReport()
        self._hold = False
        self._helped = False
        self._doubt_since: float | None = None  # the first of the in-doubt readings still waiting for a second
        self._remarked = False  # a pose line was said for this time away from upright
        self._head_moved_ago = head_moved_ago
        self._missed = missed  # the "what did I miss" hook (repeat.py)
        self._face = face
        self._say = say
        self._rotate = rotate
        self._hold_motion = hold_motion
        self._quiet = quiet
        self._busy = busy
        self._resting = resting
        self._clock = clock
        self._rng = rng or random.Random()
        self._pose = "upright"
        self._changed_at: float | None = None
        self._recent: deque[str] = deque(maxlen=RECENT_LINES)
        self._last_spoken_at = float("-inf")
        self._last_spoken_by_pose: dict[str, float] = {}
        self._last_face_at = float("-inf")
        self._last_rotate_at = float("-inf")

    def sensors_untrusted(self) -> bool:
        """True while the unit is not upright and for SENSOR_SETTLE_S after it is upright again."""
        if self._pose != "upright":
            return True
        return self._changed_at is not None and self._clock() - self._changed_at < SENSOR_SETTLE_S

    def note_set_down(self) -> None:
        """MOVE-SCENE-05: the unit was handled and is down again. Whatever feeds this (the pose
        coming back to upright, or another body's carry signal) starts the same SENSOR_SETTLE_S
        window, so light and camera readings are ignored, then runs the re-check hook once."""
        self._changed_at = self._clock()
        if self._on_set_down is not None:
            try:
                self._on_set_down()
            except Exception:
                logger.warning("the re-check after handling failed", exc_info=True)

    @property
    def pose(self) -> str:
        return self._pose

    @property
    def fallen(self) -> bool:
        return self._report.fallen

    @property
    def holding(self) -> bool:
        """Lifted or carried, from the shared handling report."""
        return self._report.holding

    def on_event(self, extra: Mapping[str, object]) -> bool:
        """Apply a changed orientation and return whether the pose changed.

        An event with the unit's pull goes through the shared handling monitor (posture with its
        hold time, fall, being held); an event with only an axis uses the calibrated axis table."""
        if not isinstance(extra.get("axis"), str):
            return False
        reading = imu_reading_from_event(extra)
        if reading is not None:
            rpy = self._head_rpy()
            if not self._trusted(reading, rpy):
                return False
            self._last_reading = reading
            self._last_reading_rpy = rpy
            return self._apply(self._feed(reading, rpy))
        pose = pose_for_axis(extra["axis"])
        return pose is not None and self._change_pose(pose)

    def _head_rpy(self) -> tuple[float, float, float]:
        return handling_head_rpy(self._head_pitch_deg(), self._head_yaw_deg())

    def _trusted(self, reading: ImuReading, rpy: tuple[float, float, float]) -> bool:
        """False for a first reading that says "not upright" only if the head is where we believe it is.

        On its side or upside down stays not upright wherever the head points, and so does a robot flat on
        its back or face, so those count at once. A lean near the limit waits for a second real reading."""
        doubt = math.radians(HEAD_DOUBT_DEG)
        leans = [_leaning(reading, (rpy[0], rpy[1] + off, rpy[2])) for off in (0.0, -doubt, doubt)]
        if not leans[0] or all(leans):
            self._doubt_since = None
            return True
        now = self._clock()
        if self._doubt_since is None:
            self._doubt_since = now
            logger.info("StackChan reading near the tilt limit not counted yet: the head alone could explain it; waiting for a second reading")
            return False
        return now - self._doubt_since >= CONFIRM_AFTER_S

    def _feed(self, reading: ImuReading, rpy: tuple[float, float, float]) -> HandlingReport:
        """The sensor is in the head, so a reading is turned back by the head pose it was taken at.
        An old reading keeps that pose: turning it by where the head is now reads as a fall."""
        self._report = self._monitor.update(reading, self._clock(), rpy)
        return self._report

    def _quiet_reading(self) -> ImuReading | None:
        """No news from the unit means no motion: the last pull as one steady g, with no turning.

        The firmware reports only a changed pose and once a minute, so an old reading must never
        count as the body still moving."""
        last = self._last_reading
        if last is None:
            return None
        ax, ay, az = last.accelerometer
        size = math.sqrt(ax * ax + ay * ay + az * az)
        if size <= 0.0:
            return None
        k = 9.80665 / size
        return ImuReading(
            accelerometer=(ax * k, ay * k, az * k),
            gyroscope=(0.0, 0.0, 0.0),
            quaternion=last.quaternion,
            temperature_c=last.temperature_c,
        )

    def _apply(self, report: HandlingReport) -> bool:
        pose = POSTURE_POSES[report.posture]
        changed = pose != self._pose and self._change_pose(pose)
        self._set_hold(self._wanted_hold())
        if pose == "upright":
            self._remarked = False
        if not report.fallen:
            self._helped = False
        elif report.ask_for_help and not self._helped:
            self._helped = True
            if self._remarked:  # one remark per fall: the pose line already said it
                logger.info("StackChan help line skipped: a line was already said for this fall")
            else:
                self._ask_for_help()
        return changed

    def _wanted_hold(self) -> bool:
        """Motors off while not upright, fallen, held in a hand or moving fast."""
        return self._pose != "upright" or not self._report.motors_on

    def _set_hold(self, held: bool) -> None:
        if held != self._hold:
            self._hold = held
            self._hold_motion(held)

    def _ask_for_help(self) -> None:
        """One call for help per fall, even inside the gaps that thin out the pose lines; not in a quiet spell."""
        quiet = self._quiet()
        if quiet:
            logger.info("StackChan help line skipped: %s", quiet if isinstance(quiet, str) else "quiet")
            return
        line = self._rng.choice(HELP_LINES)
        if self._say(line):
            self._last_spoken_at = self._clock()
            logger.info("StackChan help line said: %r", line)
        else:
            logger.info("StackChan help line not said: the voice could not start it")

    def _change_pose(self, pose: str) -> bool:
        if pose == self._pose:
            return False
        pitch = self._head_pitch_deg()
        moved_ago = self._head_moved_ago()
        if pitch > HEAD_PITCH_LIMIT_DEG or (moved_ago is not None and moved_ago < HEAD_SETTLE_S):
            logger.info(
                "StackChan orientation change to %s ignored: the head moved or is tilted up %.0f "
                "degrees (the sensor is in the head)",
                pose,
                pitch,
            )
            return False

        was = self._pose
        self._pose = pose
        self._changed_at = self._clock()
        logger.info("StackChan orientation: %s", pose)
        self._send_rotation()
        self._hold = self._wanted_hold()
        self._hold_motion(self._hold)
        if not self._busy():
            self._send_face()
        self._maybe_say()
        if pose == "upright" and was != "upright":
            self.note_set_down()
        return True

    def _maybe_say(self) -> None:
        """One line for the new pose, unless quiet, a conversation is on, or one was just said."""
        pose = self._pose
        quiet = self._quiet()
        if quiet:
            why = quiet if isinstance(quiet, str) else "quiet"
            logger.info("StackChan orientation line skipped: %s", why)
            if why == "night mode is on" and pose != "upright" and self._missed is not None:
                text = "I was turned upside down" if pose == "upside_down" else "I was tipped over"
                try:
                    self._missed("orientation", text, time.time())
                except Exception:
                    logger.warning("the missed list could not be updated", exc_info=True)
            return
        if self._busy():
            logger.info("StackChan orientation line skipped: a conversation is on")
            return
        moved_ago = self._head_moved_ago()
        if moved_ago is not None and moved_ago < HEAD_LINE_QUIET_S:
            logger.info("StackChan orientation line skipped: the head moved under 10 seconds ago")
            return
        now = self._clock()
        if self._last_spoken_at > float("-inf") and now - self._last_spoken_at < POSE_CHANGE_GAP_S:
            logger.info("StackChan orientation line skipped: one was said less than 2 seconds ago")
            return
        if now - self._last_spoken_by_pose.get(pose, float("-inf")) < LINE_GAP_S:
            logger.info("StackChan orientation line skipped: this pose spoke under 2 minutes ago")
            return
        choices = [line for line in LINE_POOLS[pose] if line not in self._recent]
        if not choices:  # the pool is smaller than the memory: use the oldest
            choices = [next(line for line in self._recent if line in LINE_POOLS[pose])]
        line = self._rng.choice(choices)
        if self._say(line):
            self._recent.append(line)
            self._last_spoken_at = now
            self._last_spoken_by_pose[pose] = now
            self._remarked = pose != "upright"
            logger.info("StackChan orientation line said: %r", line)
        else:
            logger.info("StackChan orientation line not said: the voice could not start it")

    def _send_rotation(self) -> None:
        self._rotate(180 if self._pose == "upside_down" else 0)
        self._last_rotate_at = self._clock()

    def _send_face(self) -> None:
        if self._pose == "upright" and self._resting():
            return
        self._face(FACE_FOR_POSE[self._pose])
        self._last_face_at = self._clock()

    def reassert(self) -> None:
        """Reapply the known pose controls after a reconnect, without inventing a pose or line."""
        self._hold_motion(self._wanted_hold())
        self._send_rotation()
        if self._pose != "upright":
            self._send_face()

    def on_turn_end(self, _value: object = None) -> None:
        """Restore the held pose face after speech or a turn owns the display."""
        if self._pose != "upright":
            self._send_face()

    def tick(self) -> None:
        """Refresh the pose face while the robot remains away from upright."""
        quiet_reading = self._quiet_reading()
        if quiet_reading is not None:
            self._apply(self._feed(quiet_reading, self._last_reading_rpy or self._head_rpy()))
        if (
            self._pose == "upside_down"
            and self._clock() - self._last_rotate_at >= ROTATION_REFRESH_S
        ):
            self._send_rotation()
        if self._pose == "upright" or self._busy():
            return
        if self._clock() - self._last_face_at >= FACE_REFRESH_S:
            self._send_face()

    def reset(self) -> None:
        """Restore the boot pose and clear orientation controls without speech."""
        was_upright = self._pose == "upright"
        self._pose = "upright"
        self._monitor = HandlingMonitor()
        self._last_reading = None
        self._last_reading_rpy = None
        self._report = HandlingReport()
        self._hold = False
        self._helped = False
        self._doubt_since = None
        self._remarked = False
        if not was_upright:
            self._changed_at = self._clock()
        self._rotate(0)
        if not was_upright:
            self._hold_motion(False)
            if not self._resting():
                self._face("neutral")
            self._last_face_at = self._clock()

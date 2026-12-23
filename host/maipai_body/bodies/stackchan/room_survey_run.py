# ruff: noqa: E501
"""The room survey on StackChan: after being picked up and set down, a few slow looks around with one picture per look for Home's place memory.

The shared module decides and talks to Home (``maipai_bot_host.presence.room_survey``: the plan, the look-by-look loop, the
trigger, Home's two routes). This file is only the body's part: it feeds the trigger the unit's held reading on each
orientation tick, and when a survey is due and the robot is free it runs one on its own thread through the callbacks the
behavior gives it (the head gate decides each move; the camera rules decide each picture). The head goes back to where it
was at the end. Only after a set down, never on a timer. Nothing is kept here. Placement: body (this robot's head and camera).
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable
from typing import Any

from maipai_bot_host.presence import room_survey

logger = logging.getLogger("maipai_body.room_survey")


class RoomSurveyRun:
    """``held()`` says the unit is lifted, carried or not upright. ``blocked()`` gives the reason no survey may run now
    ("" when free). ``move(yaw_left_deg, pitch_deg)`` turns the head and raises when it may not. ``grab()`` returns one
    fresh JPEG or None. ``credentials()`` answers ``(session cookie, Home's address)``."""

    def __init__(
        self,
        *,
        held: Callable[[], bool],
        blocked: Callable[[], str],
        move: Callable[[float, float], object],
        grab: Callable[[], bytes | None],
        credentials: Callable[[], tuple[str, str]],
        pose_deg: Callable[[], tuple[float, float]],
        limit_deg: float,
        heard: Callable[[], bool] = lambda: False,
        clock: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], object] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        rng: Any = random,
        trigger: Any = None,
    ) -> None:
        self._held, self._blocked, self._move, self._grab = held, blocked, move, grab
        self._credentials, self._pose_deg, self._limit, self._heard = credentials, pose_deg, limit_deg, heard
        self._clock, self._sleep, self._rng = clock, sleep, rng
        self._spawn = spawn or self._thread
        self.trigger = trigger or room_survey.Trigger()
        self._running = threading.Event()
        self._free_since: float | None = None
        self.results: list[dict] = []

    @staticmethod
    def _thread(run: Callable[[], None]) -> None:
        threading.Thread(target=run, name="stackchan-room-survey", daemon=True).start()

    @property
    def running(self) -> bool:
        return self._running.is_set()

    def tick(self) -> bool:
        """One orientation tick. True when a survey started."""
        now = self._clock()
        held = bool(self._held())
        self.trigger.note_held(now, held)
        if self.running:
            return False
        if held or self._blocked():
            self._free_since = None  # the quiet time starts again when the robot is free
            return False
        if self._free_since is None:
            self._free_since = now
        if self.trigger.due(now, now - self._free_since) is None:
            return False
        try:
            cookie, base = self._credentials()
        except Exception:
            cookie, base = "", ""
        if not cookie or not base:
            return False  # not paired: the survey waits; nothing is asked of Home
        self._running.set()
        self._spawn(lambda: self._run(base, cookie))
        return True

    def _run(self, base: str, cookie: str) -> None:
        start_yaw, start_pitch = self._pose_deg()
        sid, seen = room_survey.survey_id(self._rng), {}
        result: dict = {"stopped": "move", "sent": 0}
        try:
            result = room_survey.run_survey(
                self._move,
                self._grab,
                lambda jpeg, yaw, pitch: room_survey.post_frame(base, cookie, sid, jpeg, yaw, pitch, seen),
                lambda: room_survey.finish_survey(base, cookie, sid),
                lambda: bool(self._held()) or bool(self._blocked()),
                room_survey.glance_plan(self._rng, limit_deg=self._limit),
                sleep=self._sleep,
                recognized=lambda: bool(seen.get("recognized")),
                heard=self._heard,
            )
            logger.info("StackChan %s", room_survey.describe(result))
        except Exception:
            logger.warning("StackChan's look around the room stopped on an error. It is tried again after the next set down.", exc_info=True)
        finally:
            try:
                if not self._held():
                    self._move(-start_yaw, start_pitch)  # back to where the head was (the plan counts yaw to the left)
            except Exception:
                logger.debug("the head did not go back after the room survey", exc_info=True)
            self.results.append(result)
            self.trigger.done(self._clock(), result)
            self._running.clear()

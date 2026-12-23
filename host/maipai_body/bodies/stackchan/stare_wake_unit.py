# Placement: body (this robot's seam of the shared look to wake: it only asks the unit to open its microphone).
# ruff: noqa: E501
"""Look to wake on StackChan: a held look at the robot opens its microphone, with no wake word.

The shared runner decides (``maipai_bot_host.presence.stare_wake_runner``: the nearest face, turned to the camera, held
for the time the sensitivity sets, once per look). This module is only the body's part: it hands the runner the faces the
host detector found and, when a look was held, asks the unit to listen (``self.audio.listen``, firmware patch LW01). The
unit plays its listening cue and opens the microphone, or refuses with a reason (muted, quiet, locked, busy, no_link).

Off until Home turns on ``robot.wake.stare``. Nothing is kept or written down but a count and one activity line a wake.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from maipai_bot_host.presence import stare_wake
from maipai_bot_host.presence.stare_wake_runner import StareSettings, StareWakeRunner

from maipai_body.bodies.stackchan.activity import log_activity
from maipai_body.bodies.stackchan.care_mood_unit import _answer

logger = logging.getLogger("maipai_body.stare_wake")

GIVE_UP_AFTER = 3  # unit answers in a row that were no answer at all: it has no such tool, so stop asking until it reconnects
SLOW_LOOKS = (
    5  # this many camera looks in a row too far apart for the gate, and the log says so once
)


class StareWakeUnit:
    """The StackChan seam of look to wake.

    ``call_tool(name, args)`` asks the unit. ``blocked`` gives the reason the robot must not wake now ("" when free): a
    running turn, a muted microphone, night. ``spawn`` runs the unit call off the camera loop.
    """

    def __init__(
        self,
        call_tool: Callable[[str, dict[str, Any]], object],
        *,
        blocked: Callable[[], str],
        clock: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        self._call_tool, self._blocked, self._clock = call_tool, blocked, clock
        self._spawn = spawn or self._thread
        self._runner = StareWakeRunner(self._wake)
        self.settings = StareSettings()
        self.on = False
        self.wakes = 0
        self.last_refusal = ""
        self._asking = threading.Event()
        self._no_answer = 0
        self._gave_up = False
        self._last_look: float | None = None
        self._slow = 0
        self._slow_said = False

    @staticmethod
    def _thread(run: Callable[[], None]) -> None:
        threading.Thread(target=run, name="stackchan-stare-wake", daemon=True).start()

    def apply_settings(self, values: Mapping[str, Any]) -> None:
        """What Home said: ``robot.wake.stare``, its sensitivity and ``robot.vision``."""
        state = self.settings.apply(values)
        if state is None:
            return
        if state["on"] != self.on:
            logger.info(
                "StackChan look to wake is %s (%s)",
                "on" if state["on"] else "off",
                state["sensitivity"],
            )
        self.on = state["on"]
        self._runner.set_sensitivity(state["sensitivity"])

    def unit_connected(self) -> None:
        """The unit came back, maybe with newer firmware: ask it again."""
        self._no_answer, self._gave_up = 0, False

    def see(self, faces: Sequence[Any], width: float) -> bool:
        """One camera look. True when a held look asked the unit to listen."""
        if not self.on or self._gave_up:
            return False
        now = self._clock()
        self._pace(now, bool(faces))
        return self._runner.step(
            now, faces, width, free=not self._asking.is_set() and not self._blocked()
        )

    def _pace(self, now: float, face: bool) -> None:
        """The gate forgets a look after half a second with no picture, so a slow camera can never hold one. Say so once."""
        gap = None if self._last_look is None else now - self._last_look
        self._last_look = now if face else None
        if gap is None or not face:
            return
        self._slow = self._slow + 1 if gap > stare_wake.GRACE_S else 0
        if self._slow >= SLOW_LOOKS and not self._slow_said:
            self._slow_said = True
            logger.warning(
                "StackChan look to wake cannot fire: camera looks arrive %.1f s apart and a look is forgotten after %.1f s. "
                "Check the camera stream on the Camera page; a weak Wi-Fi link slows it.",
                gap,
                stare_wake.GRACE_S,
            )

    def _wake(self) -> None:
        """The runner asks for the wake. The unit call runs off the camera loop; its answer is logged."""
        self._asking.set()
        self._spawn(self._ask)
        return None

    def _ask(self) -> None:
        try:
            try:
                answer = _answer(self._call_tool("self.audio.listen", {}))
            except Exception as exc:
                answer = {}
                logger.debug("the unit did not answer self.audio.listen (%s)", type(exc).__name__)
            if answer.get("ok") is True:
                self._no_answer = 0
                self.wakes += 1
                self.last_refusal = ""
                log_activity("look to wake", "a held look opened the microphone")
                return
            reason = answer.get("reason")
            if isinstance(reason, str) and reason:
                self._no_answer = 0
                self.last_refusal = reason
                log_activity("look to wake", f"a held look did not open the microphone ({reason})")
                return
            self._no_answer += 1
            self.last_refusal = "no_answer"
            if self._no_answer >= GIVE_UP_AFTER:
                self._gave_up = True
                logger.warning(
                    "StackChan look to wake is paused: the unit did not answer the listen tool %d times. "
                    "Its firmware may be older than build 13524; update it on the Firmware page. It is asked again when the unit reconnects.",
                    self._no_answer,
                )
        finally:
            self._asking.clear()

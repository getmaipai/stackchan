"""One gate for every head movement the robot starts on its own (owner request 2026-10-20).

The unit kept moving because several sources could move the head (the idle settle, face following,
dance, look-at-speaker, expression gestures) and each decided for itself. ``HeadMotionGate`` is the
single answer to "may the head move now?": ambient sources are refused while the robot must be
still (power unknown, charging, night, ``robot.idle.level`` still, resting). A move that answers a
person during a turn is a response, not wandering, and passes unless the per-minute cap is hit.
The look for a face and the turn toward someone who spoke (head_search.py) are responses too:
the owner replaced the 2026-10-20 "still while charging or at idle level still" rule for them on
2026-11-12 ("natural, not annoying"); idle wandering and the settle stay ambient.
Every decision is logged at INFO, once per source and decision every ``log_every_s`` so the log
names who moved the head.
"""

from __future__ import annotations

import logging
import threading
import time
from contextlib import contextmanager
from collections import deque
from collections.abc import Callable, Iterator

logger = logging.getLogger("maipai_body.bodies.stackchan.head_gate")

# A fast back-and-forth is about four head moves a turn and up to six turns a minute (24); the cap
# only stops loops, which move hundreds of times a minute.
MAX_MOVES_PER_MIN = 30

# A caller that asked the gate and was allowed has this long to send the move: the guard in the head
# driver then lets it through without asking (and counting) a second time.
CLEARED_FOR_S = 2.0


class HeadMotionGate:
    def __init__(
        self,
        *,
        must_be_still: Callable[[], bool],
        resting: Callable[[], bool] = lambda: False,
        busy: Callable[[], str] = lambda: "",
        still_reason: Callable[[], str] = lambda: "",
        clock: Callable[[], float] = time.monotonic,
        log_every_s: float = 30.0,
        max_moves_per_min: int = MAX_MOVES_PER_MIN,
        motion_hold: Callable[[], str] = lambda: "",
        listening: Callable[[], bool] = lambda: False,
        moving: Callable[[], bool] = lambda: False,
        in_turn: Callable[[], bool] = lambda: False,
        at_center: Callable[[], bool] = lambda: False,
        never_move: Callable[[], str] = lambda: "",
    ) -> None:
        # Why the unit must not move at all, even back to center or by hand ("fallen", "upside down", "on its
        # side", "not upright"), else "". StackChan has no torque-off command: refusing the move is the only protection.
        self._never_move = never_move
        # Owner rule 2026-11-22: the gate itself knows "are we listening" (servo noise reaches the microphone) and
        # "is a head move already running". ``in_turn`` marks a turn on (moves are answers to a person).
        self._listening = listening
        self._moving = moving
        self._in_turn = in_turn
        self._at_center = at_center
        self._local = threading.local()
        self.last_reason = ""
        # The unit's movement limiter (firmware ML01): a reason such as "held or carried" while no move is allowed, else "".
        self._motion_hold = motion_hold
        self._must_be_still = must_be_still
        self._still_reason = still_reason
        self._resting = resting
        # Why the unit is occupied (listening, speaking, quiet mode) or "": no idle look then.
        self._busy = busy
        self._clock = clock
        self._log_every_s = log_every_s
        self._last_logged: dict[tuple[str, bool], float] = {}
        self._max_moves = max_moves_per_min
        self._recent: deque[float] = deque()
        self.allowed = 0
        self.denied = 0

    def allow(
        self, source: str, *, response: bool = False, essential: bool = False, paced: bool = False
    ) -> bool:
        """Whether ``source`` may move the head now. ``response`` marks a move during a turn.

        ``essential`` is a return to center or a safety hold: it passes while the head is off center, is never
        counted and never uses up the cap (a refused settle left the head looking at the ceiling). Order: essential,
        the unit's movement limit, listening, a move already running, then the ambient checks and the cap.
        A move that answers a person (``response``) or a caller that waits out each move itself (``paced``: the
        face search, the wake look) is not refused for the move it just sent; the driver's guard still is."""
        return self._allow(source, response=response, essential=essential, check_moving=not (response or paced))

    def _allow(self, source: str, *, response: bool, essential: bool, check_moving: bool) -> bool:
        verdict, reason = self._decide(source, response=response, essential=essential, check_moving=check_moving)
        self.last_reason = reason
        if verdict:
            self.allowed += 1
            self._local.cleared = (self._clock(), essential)
        else:
            self.denied += 1
        self._log(source, verdict, reason)
        return verdict

    def _decide(
        self, source: str, *, response: bool, essential: bool, check_moving: bool
    ) -> tuple[bool, str]:
        down = self._never_move()
        if down:
            # A unit that lies wrong stays as it lies: a return to center would swing it too.
            return False, f"not upright ({down})"
        listening = self._listening()
        if essential:
            # A return to center passes even while the unit is held (a refused settle left the head looking up).
            # Servo noise reaches the microphone: no move at all while listening; the settle runs after the turn.
            if listening:
                return False, "not while listening (the settle waits for the turn to end)"
            return True, "return to center or hold"
        held = self._motion_hold()
        if held:
            return False, f"movement limited ({held})"  # the unit would refuse it: do not ask
        if listening:
            return False, "not while listening"
        if check_moving and self._moving():
            return False, "a head move is already running"
        if response:
            verdict, reason = True, "answering a person"
        elif self._must_be_still():
            why = self._still_reason() or "power unknown or charging, night, or level"
            return False, f"must be still ({why})"
        elif self._busy():
            return False, f"not while {self._busy()}"
        elif self._resting():
            return False, "resting"
        else:
            verdict, reason = True, "free to move"
        # Last-resort servo protection: even answers to a person are capped per minute.
        now = self._clock()
        while self._recent and now - self._recent[0] >= 60.0:
            self._recent.popleft()
        if len(self._recent) >= self._max_moves:
            return False, f"more than {self._max_moves} head moves in a minute"
        self._recent.append(now)
        return verdict, reason

    @contextmanager
    def manual(self) -> Iterator[None]:
        """Moves the owner asked for by hand (remote pad, bench tools) pass the guard on this thread."""
        before = getattr(self._local, "manual", False)
        self._local.manual = True
        try:
            yield
        finally:
            self._local.manual = before

    def guard(self, verb: str = "set") -> str | None:
        """The backstop the head driver asks for EVERY head command, whoever sends it. Returns why the move is
        refused, or None when it may go. A caller that was just allowed by ``allow`` is not asked or counted again."""
        down = self._never_move()
        if down:  # before the manual and cleared passes: whoever asks, a fallen unit does not move
            self.denied += 1
            self.last_reason = f"not upright ({down})"
            self._log(f"direct:{verb}", False, self.last_reason)
            return self.last_reason
        if getattr(self._local, "manual", False):
            return None
        cleared = getattr(self._local, "cleared", None)
        self._local.cleared = None
        if cleared is not None and self._clock() - cleared[0] <= CLEARED_FOR_S:
            return None
        if self._allow(f"direct:{verb}", response=self._in_turn(), essential=False, check_moving=True):
            self._local.cleared = None
            return None
        return self.last_reason or "the head gate refused the move"

    def _log(self, source: str, verdict: bool, reason: str) -> None:
        now = self._clock()
        key = (source, verdict)
        if now - self._last_logged.get(key, float("-inf")) < self._log_every_s:
            return
        self._last_logged[key] = now
        logger.info("head move %s: %s (%s)", "allowed" if verdict else "refused", source, reason)

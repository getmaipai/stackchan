# Placement: host (body half of the brain icon; no Home code)
"""Tells each robot what its AI is doing, so the brain icon in its top row can pulse while it thinks (firmware patch HS05: `self.brain.state {"state", "check"}`).

The unit cannot see the AI: only this program knows when a turn is waiting for an answer, when a tool call or a fetch is running, and when the AI cannot be reached. The
states are idle, thinking, data and down. A change is sent at once, on a short thread so a slow unit never slows the turn; a state that is not idle is repeated every few
seconds (the unit forgets a report after 30 seconds and then assumes idle, so a program that went away cannot leave the icon lit). A unit without the tool is never sent
anything. Every change is logged in one line.

Thinking comes from the turn's own events (the thinking cue starts it, listening, speaking or settling ends it). `data` is raised while this program runs a tool call, a memory
lookup or a fetch for the turn (`data_scope()`); `down` is raised when the AI cannot be reached (`ai_failed(exc)`: a refused or lost connection, a timeout or an HTTP 502/503/504)
and holds for DOWN_HOLD_S or until a turn gets an answer (`ai_ok()`), so the turn's own idle events do not wipe it. Listeners (the host ring) hear every change of state.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

LOG = logging.getLogger("maipai_body.brain_state_push")
TOOL = "self.brain.state"
STATES = ("idle", "thinking", "data", "down")
DOWN_HOLD_S = 60.0  # the AI-down report stands this long after the last failed call
REPEAT_S = 10.0  # the unit forgets a report after 30 s
TURN_STATE = {"thinking": "thinking", "listening": "idle", "speaking": "idle", "settle": "idle"}

ACTIVE: BrainStatePush | None = None  # the running instance, so the turn's sink can reach it without a reference


class BrainStatePush:
    def __init__(
        self,
        *,
        units: Callable[[], list[str]],
        has_tool: Callable[[str], bool],
        send: Callable[[str, dict[str, Any]], object],
        clock: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        self._units, self._has_tool, self._send, self._clock = units, has_tool, send, clock
        self._spawn = spawn or _thread
        self._state: dict[str, str] = {}  # unit -> what it was last told
        self._sent_at: dict[str, float] = {}
        self._down_until: dict[str, float] = {}  # unit -> when the AI-down report lapses
        self._data_depth: dict[str, int] = {}  # unit -> tool calls or fetches in flight
        self._listeners: list[Callable[[str, str], object]] = []
        self._lock = threading.RLock()

    def subscribe(self, listener: Callable[[str, str], object]) -> None:
        """`listener(unit, state)` hears every change of a robot's brain state (the host ring follows it)."""
        self._listeners.append(listener)

    def note(self, state: str, unit: str | None = None) -> None:
        """The AI's state changed for `unit` (all robots when None). Never raises."""
        if state not in STATES:
            return
        try:
            targets = [unit] if unit else list(self._units())
            for target in targets:
                with self._lock:
                    if state != "down" and self._is_down(target):
                        continue  # a standing AI-down is only cleared by ai_ok() or its hold running out
                    if self._state.get(target, "idle") == state and target in self._state:
                        continue
                    self._state[target] = state
                LOG.info("brain state changed: %s (the robot's brain icon follows)", state)
                self._push(target, state)
                for listener in list(self._listeners):
                    try:
                        listener(target, state)
                    except Exception:
                        LOG.debug("brain state listener failed", exc_info=True)
        except Exception:
            LOG.debug("brain state note failed", exc_info=True)

    def _is_down(self, unit: str) -> bool:
        return self._clock() < self._down_until.get(unit, float("-inf"))

    def ai_failed(self, unit: str | None = None) -> None:
        """The AI could not be reached: `down` stands for DOWN_HOLD_S."""
        for target in [unit] if unit else list(self._units()):
            with self._lock:
                self._down_until[target] = self._clock() + DOWN_HOLD_S
            self.note("down", target)

    def ai_ok(self, unit: str | None = None) -> None:
        """The AI answered: a standing `down` ends at once."""
        for target in [unit] if unit else list(self._units()):
            with self._lock:
                was_down = target in self._down_until
                self._down_until.pop(target, None)
            if was_down:
                self.note("idle", target)

    def data_begin(self, unit: str | None = None) -> None:
        for target in [unit] if unit else list(self._units()):
            with self._lock:
                self._data_depth[target] = self._data_depth.get(target, 0) + 1
            self.note("data", target)

    def data_end(self, unit: str | None = None) -> None:
        for target in [unit] if unit else list(self._units()):
            with self._lock:
                depth = max(0, self._data_depth.get(target, 0) - 1)
                self._data_depth[target] = depth
            if depth == 0:
                self.note("thinking", target)  # the answer is still being waited for

    def note_turn(self, turn_state: str, unit: str | None = None) -> None:
        """One turn event ("thinking", "listening", "speaking", "settle")."""
        state = TURN_STATE.get(turn_state)
        if state is not None:
            if state == "thinking" and self._data_depth.get(unit or "", 0) > 0:
                return  # a fetch in flight outranks the plain thinking cue
            self.note(state, unit)

    def tick(self) -> None:
        """Repeat a standing non-idle state so the unit does not forget it. Never raises."""
        now = self._clock()
        for unit, state in list(self._state.items()):
            if state == "down" and not self._is_down(unit):
                self._down_until.pop(unit, None)
                self.note("idle", unit)  # the hold ran out: the next failed call raises it again
                continue
            if state != "idle" and now - self._sent_at.get(unit, float("-inf")) >= REPEAT_S:
                self._push(unit, state)

    def _push(self, unit: str, state: str) -> None:
        try:
            if not self._has_tool(unit):
                return
        except Exception:
            return
        self._sent_at[unit] = self._clock()

        def run() -> None:
            try:
                self._send(unit, {"state": state})
                LOG.info("brain state pushed to %s: %s ok", unit, state)
            except Exception as exc:  # a lost link or a slow unit: the repeat or the next change tries again
                LOG.info("brain state not sent to %s: %s", unit, exc)

        self._spawn(run)


def _thread(fn: Callable[[], None]) -> Any:
    t = threading.Thread(target=fn, name="brain-state", daemon=True)
    t.start()
    return t


def note_turn(turn_state: str, unit: str | None = None) -> None:
    """For the turn's sink: forwards one turn event to the running push, if any."""
    push = ACTIVE
    if push is not None:
        push.note_turn(turn_state, unit)


def _unit_now(unit: str | None) -> str | None:
    if unit:
        return unit
    try:
        from maipai_body.bodies.stackchan.xiaozhi.server import ACTIVE_UNIT

        return ACTIVE_UNIT.get()
    except Exception:
        return None


@contextlib.contextmanager
def data_scope(unit: str | None = None):
    """Wrap a tool call, a memory lookup or a fetch made for a turn: the brain icon and the ring show getting data while it runs."""
    push = ACTIVE
    target = _unit_now(unit)
    if push is not None:
        push.data_begin(target)
    try:
        yield
    finally:
        if push is not None:
            push.data_end(target)


def is_unreachable(exc: BaseException) -> bool:
    """True for the failures that mean the AI cannot be reached: a refused or lost connection, a timeout, an HTTP 502, 503 or 504."""
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status in (502, 503, 504):
        return True
    return type(exc).__name__ in {"ConnectionError", "ConnectTimeout", "ReadTimeout", "Timeout", "ChunkedEncodingError"}


def ai_failed(exc: BaseException, unit: str | None = None) -> bool:
    """For the brains' error paths: raise `down` when the failure means the AI cannot be reached. True when it did."""
    push = ACTIVE
    if push is None or not is_unreachable(exc):
        return False
    push.ai_failed(_unit_now(unit))
    return True


def ai_ok(unit: str | None = None) -> None:
    """For the brains' success paths: an answer arrived, so any standing `down` ends."""
    push = ACTIVE
    if push is not None:
        push.ai_ok(_unit_now(unit))

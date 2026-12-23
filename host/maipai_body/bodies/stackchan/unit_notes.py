# Placement: body (this robot's own unit tools; the host only reads and keeps what the unit says).
# ruff: noqa: E501
"""What the unit says about itself between questions: whether it fell asleep by itself, and why it made a sound.

Two unit tools feed this (firmware patches SL01 and SR01):

- ``self.rest.get``: the unit puts its sleeping face on after its own quiet time, with no host. The host's state frame
  and the pulse report asleep when either the host's rest routine or the unit itself says so.
- ``self.audio.last_sounds``: the last eight named sounds with the reason each was asked for (battery_full, back_online,
  hourly_chime, picked_up and so on) and what happened. A sound nobody asked for by name is written once as a ``robot activity:`` line,
  so "what was that sound" has an answer after the unit's own short list has moved on.

``poll`` is safe to call on every check-in. A unit whose firmware has neither tool answers nothing: the readings stay
unknown and nothing is guessed.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from maipai_body.bodies.stackchan.activity import log_activity
from maipai_body.bodies.stackchan.care_mood_unit import _answer, _count

logger = logging.getLogger("maipai_body.bodies.stackchan.unit_notes")

KEEP_SOUNDS = 40
# Reasons a person or a host asked for by name; they are kept but not written to the log.
_ASKED_FOR = frozenset({"tool", "game", "page", "remote", "reaction", "listening", "find"})


class UnitNotes:
    """One unit's own notes. ``asleep`` and ``last_sounds`` read the last poll; nothing here asks the unit a question."""

    def __init__(self, call_tool: Callable[[str, dict[str, Any]], object], *, clock: Callable[[], float] = time.time) -> None:
        self._call_tool = call_tool
        self._clock = clock
        self._lock = threading.Lock()
        self._asleep: bool | None = None
        self._rest: dict[str, Any] | None = None
        self._sounds: list[dict[str, Any]] = []  # newest first, each with the host's own time
        self._seen_uptime: float | None = None  # the unit uptime of the newest sound already kept

    @property
    def asleep(self) -> bool:
        """True only when the unit itself said it is asleep at the last poll."""
        return self._asleep is True

    def rest(self) -> dict[str, Any] | None:
        """The unit's last rest answer (after_s, asleep, by, quiet_s), or None when it has no such tool."""
        with self._lock:
            return dict(self._rest) if self._rest is not None else None

    def last_sounds(self) -> list[dict[str, Any]]:
        """The sounds kept so far, newest first: name, why, result and ``at`` (this host's clock, seconds)."""
        with self._lock:
            return [dict(s) for s in self._sounds]

    def unit_connected(self) -> None:
        """The unit came back and may have restarted: its uptime starts again, and so does its own sound list."""
        with self._lock:
            self._seen_uptime = None
            self._asleep = None

    def poll(self) -> None:
        """Read both tools once. A tool that does not answer leaves its reading as it was (asleep becomes unknown)."""
        try:
            rest = _answer(self._call_tool("self.rest.get", {}))
        except Exception:
            logger.debug("the unit did not answer self.rest.get", exc_info=True)
            rest = {}
        try:
            sounds = _answer(self._call_tool("self.audio.last_sounds", {}))
        except Exception:
            logger.debug("the unit did not answer self.audio.last_sounds", exc_info=True)
            sounds = {}
        with self._lock:
            if rest.get("ok") is True and isinstance(rest.get("asleep"), bool):
                if rest["asleep"] != self._asleep and self._asleep is not None:
                    logger.info("the unit %s (by %s)", "fell asleep" if rest["asleep"] else "woke up", rest.get("by") or "unit")
                self._asleep, self._rest = rest["asleep"], rest
            else:
                self._asleep = None
            if sounds.get("ok") is True and isinstance(sounds.get("sounds"), list):
                self._keep(sounds["sounds"])

    def _keep(self, entries: list[Any]) -> None:
        """Add the entries not seen yet. ``ago_s`` counts back from now, so now minus ago is a clock that only moves forward
        between polls; an entry at or before the newest one kept is one already seen."""
        now = self._clock()
        fresh: list[dict[str, Any]] = []
        for entry in entries:  # newest first
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or not isinstance(entry.get("why"), str):
                continue
            ago = _count(entry.get("ago_s"))
            if ago is None:
                continue
            at = now - ago
            if self._seen_uptime is not None and at <= self._seen_uptime + 1.5:
                break
            fresh.append({"name": entry["name"], "why": entry["why"], "result": str(entry.get("result") or ""), "at": round(at)})
        if not fresh:
            return
        self._seen_uptime = float(fresh[0]["at"])
        for sound in reversed(fresh):  # oldest first into the log
            if sound["why"] not in _ASKED_FOR:
                log_activity("unit sound", f"{sound['name']} {'played' if sound['result'] == 'played' else 'held back'} (why: {sound['why']})")
        self._sounds = (fresh + self._sounds)[:KEEP_SOUNDS]

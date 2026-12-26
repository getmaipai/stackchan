"""The canned lines for a lost and a returned brain, driven by the shared rules.

``maipai_bot_host.speech.offline_rules.ClipRules`` decides when the robot says "I lost Home" and "I am back" (a grace
before the first, a cooldown, never right after it spoke). This file is the body's part: it reads the link and speech
times, asks the rules once a tick, and plays Home's recorded line of the matching class through ``say``. The unanswered
turn (``error.generic``) has no recorded class here: StackChan's own no-answer feedback covers it.
Placement: body (this robot's line classes and how a line is played).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

import requests

from maipai_bot_host.speech.offline_rules import BACK, LOST, RETRY, ClipRules

logger = logging.getLogger("maipai_body.clip_watch")

# Home's recorded set keeps these classes for this robot (home_lines.CLASSES): the rule id maps to the class played.
CLASS_OF = {LOST: "unreachable", RETRY: "unreachable", BACK: "reconnect"}
EVERY_S = 1.5


class ClipWatch:
    """``read()`` answers the keywords of ``ClipRules.observe`` (all times on the one clock); ``say(cls, look)`` plays a line."""

    def __init__(
        self,
        *,
        clock: Callable[[], float],
        read: Callable[[], dict],
        say: Callable[[str, str | None], bool],
        rules: ClipRules | None = None,
    ) -> None:
        self._clock, self._read, self._say = clock, read, say
        self.rules = rules or ClipRules()

    def tick(self) -> list[tuple[str, str | None]]:
        """One look at the link. Returns what was asked to play (class, look)."""
        played: list[tuple[str, str | None]] = []
        for clip_id, look in self.rules.observe(self._clock(), **self._read()):
            cls = CLASS_OF.get(clip_id)
            if cls is None:
                logger.debug("No recorded line class for %s on this robot; skipped", clip_id)
                continue
            try:
                self._say(cls, look)
            except Exception:
                logger.warning("StackChan could not play the %s line; it stays quiet this time", cls, exc_info=True)
            played.append((cls, look))
        return played

    def run(self, stopping: threading.Event) -> None:
        while not stopping.is_set():
            try:
                self.tick()
            except Exception:
                logger.warning("StackChan clip watch tick failed", exc_info=True)
            stopping.wait(EVERY_S)


class HomeLinkProbe(requests.Session):
    """The session the state reporter sends its report with: the answer to each report says whether Home is reachable.
    ``connected`` is None before the first report, True after an answer below 500, False after a failure or a server error."""

    def __init__(self) -> None:
        super().__init__()
        self.connected: bool | None = None

    def request(self, *args: Any, **kwargs: Any):  # noqa: D102
        try:
            response = super().request(*args, **kwargs)
        except Exception:
            self.connected = False
            raise
        self.connected = response.status_code < 500
        return response


def for_bridge(bridge: Any, probe: HomeLinkProbe, clock: Callable[[], float]) -> ClipWatch:
    """The watch over a running turn bridge: speech times come from the bridge, the link from the probe, the line plays through
    the bridge's ``say_home_line`` (the one lease and self-voice path)."""

    def read() -> dict:
        now = clock()
        speaking = bool(getattr(bridge, "_speaking_since", None))
        ended = list((getattr(bridge, "_speech_ended", None) or {}).values())
        return dict(
            app_running=True,
            connected=probe.connected,
            speech_at=now if speaking else (max(ended) if ended else None),
            user_at=None,
            audio_at=None,
        )

    return ClipWatch(clock=clock, read=read, say=lambda cls, look: bridge.say_home_line(cls))

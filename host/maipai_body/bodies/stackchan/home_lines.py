# ruff: noqa: E501
"""The lines Home recorded for this robot in its companion's voice: keep the set fresh, so "I can't reach Home" sounds like the companion.

The shared module does the work (``maipai_bot_host.speech.recorded_set``: fetch, check, swap in whole, pick a line). This
file is only the body's part: where the set is kept, which lines this robot plays, and a quiet thread that asks Home for
the set when the service starts and once an hour after. The sound is played by the host through the unit's speaker, like
a reply, so a new set needs no firmware load. With no set installed the robot says its own built-in line, as before.
Placement: body (this robot's data folder and line classes).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from maipai_bot_host.speech import recorded_set

logger = logging.getLogger("maipai_body.home_lines")

FOLDER = "home-lines"
CLASSES = ("unreachable", "reconnect")  # the lines this robot plays today; the rest of Home's set is not fetched
EVERY_S = 3600.0


def wanted(clip_id: str) -> bool:
    return recorded_set.line_class(clip_id) in CLASSES


class HomeLinesSync:
    """``credentials()`` answers ``(session cookie, Home's address)``, as the other hub readers here do."""

    def __init__(self, folder: Path, credentials: Callable[[], tuple[str, str]], *, fetcher: Callable[..., Callable[[str], bytes]] = recorded_set.fetcher) -> None:
        self.folder, self._credentials, self._fetcher = Path(folder), credentials, fetcher
        self.last = ""

    def sync(self) -> str:
        """One sync with Home. Returns the shared result word; a change of result is logged once, with what to do."""
        try:
            cookie, base = self._credentials()
        except Exception:
            cookie, base = "", ""
        if not cookie or not base:
            return "not paired"
        result = recorded_set.sync(self._fetcher(base, cookie), self.folder, wanted=wanted)
        if result != self.last:
            if result.startswith("failed"):
                logger.warning("StackChan could not fetch its recorded lines from Home (%s). It keeps the lines it has and asks again in an hour.", result)
            elif result == "updated":
                logger.info("StackChan has a new set of recorded lines from Home")
            self.last = result
        return result

    def run(self, stopping: threading.Event) -> None:
        while not stopping.is_set():
            self.sync()
            stopping.wait(EVERY_S)

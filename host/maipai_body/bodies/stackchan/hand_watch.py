# ruff: noqa: E501
"""HUM-95 on StackChan: a wave gets a greeting back and an open palm holds the robot still.

The shared feed decides (``maipai_bot_host.presence.hand_feed``: one camera frame to Home's hands route at most four times
a second, the shared detector reads the hand points Home answers with). This module is only the body's part: it hands the
feed the newest frame the unit streamed (a copy of nothing: the same bytes the face watch reads), the paired hub's address
and session, and what the two gestures do here.

Off until Home turns on ``robot.hand_gestures``, and off while the camera setting is ``none``. A frame goes out only while
a person is in view. Nothing is written or logged, and a gesture never does anything but those two moves.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from maipai_bot_host.presence.hand_feed import KEY_ON, HandFeed, post_hands

logger = logging.getLogger("maipai_body.hand_watch")

KEY_VISION = "robot.vision"
HOLD_STILL_S = 10.0  # how long an open palm keeps the head still


class HandWatch:
    """The StackChan seam of the shared hand feed.

    ``grab`` returns (jpeg, arrival time) of the newest streamed frame or None. ``credentials`` returns the hub session
    and address. ``eligible`` says whether a person is in view and the robot is free to watch. ``keep_frames(on)`` asks
    the camera path to keep the newest frame for this reader only while the setting is on.
    """

    def __init__(
        self,
        *,
        grab: Callable[[], tuple[bytes, float] | None],
        credentials: Callable[[], tuple[str, str]],
        eligible: Callable[[], bool],
        on_wave: Callable[[], object],
        on_palm: Callable[[], object],
        keep_frames: Callable[[bool], object] | None = None,
        post: Callable[..., tuple[int, dict[str, Any]]] = post_hands,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._grab, self._credentials, self._post = grab, credentials, post
        self._on_wave, self._on_palm, self._keep_frames = on_wave, on_palm, keep_frames
        self._known: dict[str, Any] = {}
        self._sent_at: float | None = None
        self.enabled = threading.Event()
        self.gestures = 0
        self.feed = HandFeed(self._frame, self._ask, self._gesture, eligible, clock=clock)

    def apply_settings(self, values: Mapping[str, Any]) -> None:
        """What Home said: ``robot.hand_gestures`` and ``robot.vision``. Home sends one changed setting at a time."""
        mine = {k: v for k, v in values.items() if k in (KEY_ON, KEY_VISION)}
        if not mine:
            return
        self._known.update(mine)
        on = self._known.get(KEY_ON) is True and self._known.get(KEY_VISION, "continual") != "none"
        if on != self.enabled.is_set():
            logger.info("StackChan hand gestures are %s", "on" if on else "off")
            if self._keep_frames is not None:
                self._keep_frames(on)
        if on:
            self.enabled.set()
        else:
            self.enabled.clear()

    def _frame(self) -> bytes | None:
        """The newest frame, once: the same picture is never sent twice."""
        item = self._grab()
        if item is None or item[1] == self._sent_at:
            return None
        self._sent_at = item[1]
        return item[0]

    def _ask(self, jpeg: bytes) -> tuple[int, dict[str, Any]]:
        cookie, base = self._credentials()
        if not cookie or not base:
            return 0, {}  # not paired: nothing leaves the robot
        return self._post(base, f"session={cookie}", jpeg)

    def _gesture(self, name: str) -> None:
        self.gestures += 1
        if name == "wave":
            self._on_wave()
        elif name == "open_palm":
            self._on_palm()

    def step(self) -> None:
        """One tick of the feed (the service thread calls ``run``)."""
        self.feed.step(self.enabled.is_set())

    def start(self, stopping: threading.Event) -> threading.Thread:
        thread = threading.Thread(
            target=self.feed.run,
            args=(self.enabled, stopping),
            name="stackchan-hand-watch",
            daemon=True,
        )
        thread.start()
        return thread

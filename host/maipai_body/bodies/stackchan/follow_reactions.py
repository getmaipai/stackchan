"""HUM-97: "follow what I react to". While a television plays and no conversation is open, the unit's microphone audio goes to Home.

Privacy, in order: the per-robot setting ``robot.follow_reactions`` is off by default; Home must answer that it is listening; nothing may
gate it (mute, full quiet, night, a conversation, the robot speaking). Only then does the unit get a short lease on idle audio (firmware patch
MT01), which it ends by itself and refuses on its own when muted, locked or quiet. The audio stays in memory: never stored, never logged.

The shared ``MediaWordsSender`` holds the clip rules; this class is the unit and network glue. ``tick`` and ``send_pending`` block, so they run
on this class's own thread (``start``); ``on_audio`` only buffers and is safe on the event loop.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

import numpy as np
from maipai_bot_host.speech.media_words import MediaWordsSender

LOG = logging.getLogger("maipai_body.follow_reactions")

SETTING = "robot.follow_reactions"
PATH = "/api/devices/me/media-words"
LEASE_S = 15
RENEW_S = 5.0
#: Home's yes is trusted 10 s; ask a little before that, so the clip being gathered is never dropped between two asks.
ASK_AGAIN_S = 8.0


class FollowReactions:
    def __init__(
        self,
        *,
        ask: Callable[[], bool],
        post: Callable[[bytes], int],
        lease: Callable[[str, int], bool],
        unit: Callable[[], str | None],
        blocked: Callable[[str], str | None],
        speaking: Callable[[str], bool],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ask, self._post, self._lease = ask, post, lease
        self._unit, self._blocked, self._speaking, self._clock = unit, blocked, speaking, clock
        self._sender = MediaWordsSender()
        self._lock = threading.Lock()  # the sender, and what on_audio reads
        self._enabled = False
        self._listen = False
        self._asked_at: float | None = None
        self._leased: str | None = None  # the unit that was asked to stream
        self._leased_at = 0.0
        self._clip: bytes | None = None  # at most one clip waits to be sent
        self._stop = threading.Event()

    def apply_settings(self, values: dict[str, Any]) -> None:
        """Home's settings (a change or the connect snapshot). Only ``true`` turns it on."""
        if SETTING not in values:
            return
        with self._lock:
            self._enabled = values[SETTING] is True
            self._sender.set_enabled(self._enabled)
            if not self._enabled:
                self._drop()

    def reset(self) -> None:
        """A unit connected again or went away: drop what was heard and ask afresh."""
        with self._lock:
            self._drop()
            self._leased_at = float("-inf")

    def _drop(self) -> None:
        self._sender.set_enabled(False)
        self._sender.set_enabled(self._enabled)
        self._asked_at = None
        self._listen = False
        self._clip = None

    def _allowed(self, unit: str) -> bool:
        return self._enabled and self._blocked(unit) is None

    def on_audio(self, unit: str, pcm: bytes) -> None:
        """16 kHz mono int16 from the unit's idle frame."""
        with self._lock:
            if unit != self._leased or not self._listen:
                return
            if not self._allowed(unit):
                self._drop()
                return
            samples = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2")
            clip = self._sender.offer(samples, 16000, self._clock(), robot_speaking=self._speaking(unit))
            if clip is not None:
                self._clip = clip

    def tick(self) -> None:
        unit = self._unit()
        if unit is None or not self._allowed(unit):
            with self._lock:
                self._drop()
            self._release()
            return
        now = self._clock()
        with self._lock:
            due = self._asked_at is None or now - self._asked_at >= ASK_AGAIN_S
        if due:
            try:
                listen = bool(self._ask())
            except Exception as error:
                LOG.debug("Home could not be asked about media words: %s", type(error).__name__)
                listen = False
            with self._lock:
                if not self._enabled:
                    return
                self._sender.asked(listen, now)
                self._listen, self._asked_at = listen, now
        if not self._listen or not self._allowed(unit):
            self._release()
        elif unit != self._leased or now - self._leased_at >= RENEW_S:
            if self._leased not in (None, unit):
                self._release()
            self._leased, self._leased_at = unit, now
            self._tell(unit, LEASE_S)

    def send_pending(self) -> None:
        with self._lock:
            clip, self._clip = self._clip, None
        unit = self._leased
        if clip is None or unit is None or not self._allowed(unit):
            return
        try:
            status = int(self._post(clip))
        except Exception as error:
            LOG.info("Home did not take the media words clip (%s); trying again later", type(error).__name__)
            status = 0
        if status != 200:
            with self._lock:
                self._sender.answered(status, self._clock())
                self._listen, self._asked_at = False, self._clock()
            self._release()

    def _release(self) -> None:
        """Tell the unit to stop at once, once."""
        unit, self._leased = self._leased, None
        if unit is not None:
            self._tell(unit, 0)

    def _tell(self, unit: str, seconds: int) -> None:
        try:
            self._lease(unit, seconds)
        except Exception as error:  # an older firmware has no such tool; the lease ends by itself
            LOG.debug("the unit did not take the idle microphone request: %s", type(error).__name__)

    def start(self, stop_event: threading.Event) -> None:
        def run() -> None:
            while not stop_event.wait(0.5):
                try:
                    self.send_pending()
                    self.tick()
                except Exception:
                    LOG.warning("Following reactions failed; it will try again", exc_info=True)
            self._release()

        threading.Thread(target=run, name="follow-reactions", daemon=True).start()


def wire_follow_reactions(voice: Any, behavior: Any, night: Any, bridge: Any, credentials: Callable[[], tuple[str, str]], stop_event: threading.Event) -> FollowReactions:
    """Connect the feature to the unit server, Home and the gates. ``credentials`` answers ``(cookie, base_url)``."""
    import requests

    def call(method: str, **kwargs: Any) -> Any:
        cookie, base = credentials()
        base = base.rstrip("/")
        headers = {"Cookie": f"session={cookie}", "Origin": base, **kwargs.pop("headers", {})}
        return requests.request(method, base + PATH, headers=headers, timeout=3.0, **kwargs)

    def ask() -> bool:
        response = call("GET")
        return response.status_code == 200 and response.json().get("listen") is True

    def post(wav: bytes) -> int:
        return call("POST", data=wav, headers={"Content-Type": "audio/wav"}).status_code

    def lease(unit: str, seconds: int) -> bool:
        reply = voice.robot.client.for_unit(unit)._call("self.media.listen", {"seconds": seconds})
        return "true" in str(reply).lower()

    def unit() -> str | None:
        units = list(voice._sessions)
        if not units:
            return None
        primary = behavior.primary_unit()
        return primary if primary in units else units[0]

    def blocked(_unit: str) -> str | None:
        privacy = behavior.privacy
        if not privacy.known:
            return "the unit has not said whether it is muted"
        if privacy.muted_reason() is not None:
            return privacy.muted_reason()
        if night.night:
            return "night"
        if voice._turns_running or getattr(bridge, "_captures", None):
            return "a conversation"
        return None

    feature = FollowReactions(ask=ask, post=post, lease=lease, unit=unit, blocked=blocked, speaking=lambda u: u in voice._speaking)
    behavior.settings_listeners.append(feature.apply_settings)
    voice.session_listeners.append(lambda _unit: feature.reset())
    voice.media_audio_handler = feature.on_audio
    feature.start(stop_event)
    return feature

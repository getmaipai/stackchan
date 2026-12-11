# Placement: host (body half of the hearing and speaking icons; no Home code)
"""Tells each robot whether its speech engines work, so its top row can cross out the hearing or speaking icon (firmware patch HS01: `self.speech.health {"stt", "tts"}`).

The unit owns every other state of the two icons (listening, speaking, muted, moving, volume). The one thing it cannot see is the speech-to-text and text-to-speech
engines, which run on this computer. This module probes them, says plainly which is down, and sends the answer: at once when it changes, and again every few
minutes while it stands (the unit forgets a report after ten minutes and then assumes the engines work). A unit without the tool (an older image) is never sent anything.

An engine counts as working when it cannot be shown to be broken: the built-in engines run inside this program, and an address that answers `/health` with a 2xx is up.
"""

from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

LOG = logging.getLogger("maipai_body.speech_health_push")
REPEAT_S = 240.0  # the unit forgets a report after 600 s, so repeat well inside that
PROBE_TIMEOUT_S = 2.0
TOOL = "self.speech.health"


def http_up(url: str, *, timeout: float = PROBE_TIMEOUT_S, opener: Callable[..., Any] = urllib.request.urlopen) -> bool:
    """True when `<url>/health` answers with a 2xx status in time. Any error, a refusal or a timeout means the engine is down."""
    base = url.rstrip("/")
    try:
        with opener(base + "/health", timeout=timeout) as reply:
            status = int(getattr(reply, "status", 200))
        return 200 <= status < 300
    except (OSError, ValueError, urllib.error.URLError):
        return False


def availability(stt_url: str | None, tts_url: str | None, probe: Callable[[str], bool] = http_up) -> tuple[bool, bool]:
    """(speech-to-text works, text-to-speech works). A missing address is a built-in engine that runs inside this program, so it counts as working.

    The two engines are often one program at one address; it is then probed once."""
    seen: dict[str, bool] = {}

    def check(url: str | None) -> bool:
        if not url:
            return True
        if url not in seen:
            seen[url] = bool(probe(url))
        return seen[url]

    return check(stt_url), check(tts_url)


def args_for(stt_ok: bool, tts_ok: bool, delivery: str | None = None) -> dict[str, Any]:
    """The tool arguments for one report. `delivery` ("streaming" or "buffered", speech/delivery_mode.py) is added only while adaptive delivery is on."""
    args: dict[str, Any] = {"stt": bool(stt_ok), "tts": bool(tts_ok)}
    if delivery is not None:
        args["delivery"] = delivery
    return args


class SpeechHealthPush:
    def __init__(
        self,
        *,
        check: Callable[[], tuple[bool, bool]],
        units: Callable[[], list[str]],
        has_tool: Callable[[str], bool],
        send: Callable[[str, dict[str, Any]], object],
        clock: Callable[[], float] = time.monotonic,
        delivery: Callable[[], str | None] | None = None,
    ) -> None:
        self._check, self._units, self._has_tool, self._send, self._clock = check, units, has_tool, send, clock
        self._delivery = delivery  # None, or a reader of the adaptive delivery mode (None while the feature is off)
        self._shown: dict[str, tuple[tuple[bool, bool], float]] = {}  # unit -> (what was last sent, when)
        self._shown_delivery: dict[str, str | None] = {}
        self._last_state: tuple[bool, bool] | None = None

    def tick(self) -> None:
        """One pass: send a changed report at once, repeat a standing problem, say "all well" once when it is over. Never raises."""
        try:
            state = self._check()
        except Exception:
            return  # the probe itself failed: say nothing new rather than guess
        if state != self._last_state:
            LOG.info("speech health changed: stt=%s tts=%s (the robot's hearing and speaking icons follow)", "ok" if state[0] else "DOWN", "ok" if state[1] else "DOWN")
            self._last_state = state
        try:
            mode = self._delivery() if self._delivery is not None else None
        except Exception:
            mode = None
        now = self._clock()
        live = set(self._units())
        for unit in list(self._shown):
            if unit not in live:
                del self._shown[unit]  # a unit that left starts fresh when it comes back
                self._shown_delivery.pop(unit, None)
        for unit in live:
            last, at = self._shown.get(unit, ((True, True), float("-inf")))
            known = unit in self._shown
            mode_changed = known and mode is not None and self._shown_delivery.get(unit) != mode
            if state == last and known and not mode_changed and (state == (True, True) or now - at < REPEAT_S):
                continue  # nothing new, or said recently
            if state == (True, True) and not known and mode is None:
                self._shown[unit] = (state, now)  # a new unit that was never told a problem needs no "all well"
                LOG.info("speech health for %s: stt=ok tts=ok, nothing to push (the unit assumes the engines work until told otherwise)", unit)
                continue
            if not self._has_tool(unit):
                LOG.info("speech health not sent to %s: this unit's firmware has no self.speech.health tool (flash a build with patch HS01)", unit)
                continue
            try:
                self._send(unit, args_for(*state, mode))
            except Exception as exc:
                LOG.info("speech health push to %s failed (stt=%s tts=%s): %s; asking again on the next pass", unit, state[0], state[1], exc)
                continue  # the unit did not take it: asked again on the next pass
            LOG.info("speech health pushed to %s: stt=%s tts=%s ok", unit, state[0], state[1])
            self._shown[unit] = (state, now)
            self._shown_delivery[unit] = mode

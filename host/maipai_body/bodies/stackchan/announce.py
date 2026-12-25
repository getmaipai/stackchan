"""Hub announcements: Home pushes "say this" and the robot says it ("Dinner is ready").

The hub sends a device command ``announce`` with ``{text, urgent?, card_kind?}``. The robot shows the card and
plays the notification tone through the unit's existing reminder tool (a one second reminder: the
upstream firmware draws the card with the text and plays its notification sound when it fires),
then says the line through the body's own speech path. Nothing here needs new firmware.

Gates, in this order (the reply says which one stopped it, so Home can fall back to its own
notice):

* ``robot.announce.enabled`` off (default on): refused;
* muted (``robot.muted``) or full quiet (``robot.quiet``): refused, urgent or not;
* quiet hours or the sensor's night: refused unless ``urgent`` is true ("day only unless urgent");
* a line longer than 200 characters is cut at a word, an empty one is refused.

Wake first (owner rule, 2026-12-24): the body never speaks asleep. When anything needs it to speak and it is asleep,
``tick`` wakes it first (``wake``), confirms it is awake (``asleep`` reads False), then says the line; this is the one
gate in the speech path. A wake that does not take within ``WAKE_FOR_S`` refuses with ``wake_failed`` and nothing is said.
The one exception: a body that is carried or has fallen asleep with its head tucked (``tucked``) speaks without any wake motion
and never moves its head until set down. After the line ``wake`` is called again so the rest clock restarts and the body does not doze off mid-sentence. The
gates above still decide WHETHER to speak; the wake only makes speaking mean awake.

The answer to the hub is ``result``: ``said`` or ``refused:<reason>`` (``wake_failed``, ``quiet_hours``, ``busy``,
``muted``, ``disabled``, ``empty``), plus ``heard_by_someone`` when the robot can tell. ``handle_and_wait`` gives it.

The two ``robot.muted`` and ``robot.quiet`` keys are read when they are present in the settings
frame and treated as off when they are not; Home owns whether they exist.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from maipai_bot_host.settings_keys import (
    ANNOUNCE_ENABLED_KEY,
    MUTED_KEY,
    QUIET_KEY,
)

logger = logging.getLogger("maipai_body.bodies.stackchan.announce")

TEXT_MAX = 200
SPEAK_FOR_S = 12.0  # keep trying to say it while a turn is busy, then give up
WAKE_FOR_S = 8.0  # a sleeping body gets this long to confirm it is awake before it refuses to speak
ANSWER_POLL_S = 0.25
CARD_SECONDS = 1  # the reminder fires this many seconds after it is created
GREET_NOD_WINDOW_S = 30.0  # a nod goes with the words while the greeting face is still fresh
CARD_LABELS = {  # the unit's card title is fixed ("Reminder:"), so the kind leads the card text
    "weather_alert": "Weather alert",
    "alert": "Alert",
    "notice": "Notice",
}
SAME_CARD_S = 600.0  # the same line is not drawn again within this long
CARD_HOLD_S = 300.0  # a card nobody answered is cleared after this long, on a unit that can
CARD_GAP_S = 60.0  # the unit stacks cards and OK removes one at a time: a quiet gap keeps them from piling up
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def clean_text(text: object) -> str:
    """One line of plain words: control characters dropped, spaces folded, cut at a word."""
    if not isinstance(text, str):
        return ""
    folded = " ".join(_CONTROL.sub(" ", text).split())
    if len(folded) <= TEXT_MAX:
        return folded
    cut = folded[:TEXT_MAX]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut).rstrip()


class Announcer:
    """Delivers one announcement at a time. ``show`` creates the card and tone on the unit."""

    def __init__(
        self,
        *,
        show: Callable[[str], object],
        say: Callable[[str], bool],
        night: Callable[[], bool] = lambda: False,
        clock: Callable[[], float],
        missed: Callable[[str, str, float], object] = lambda _kind, _text, _at: None,
        in_view: Callable[[], bool | None] = lambda: None,
        nod: Callable[[], object] = lambda: None,
        greeted_at: Callable[[], float | None] = lambda: None,
        asleep: Callable[[], bool] = lambda: False,
        wake: Callable[[], object] = lambda: None,
        sleep: Callable[[float], object] = time.sleep,
        tucked: Callable[[], bool] = lambda: False,
        clear: Callable[[], object] | None = None,
    ) -> None:
        # ``clear()`` removes the card on the unit (tool self.card.clear, firmware patch AC01). A unit without it refuses once and is
        # not asked again; without it the host's gap rule keeps cards from piling up.
        self._clear = clear
        self._clear_works = clear is not None
        # ``tucked()`` is True while the body is carried, held or has fallen (the firmware's own detection): then it may
        # speak with its face awake but is never asked to wake or move its head, so it cannot tip over or break.
        self._tucked = tucked
        # ``missed(kind, text, at)`` is the "what did I miss" hook (repeat.py); ``in_view`` is True
        # or False when the robot knows whether anyone is in front of it, None when it does not.
        self._missed = missed
        self._in_view = in_view
        self._nod = nod
        self._greeted_at = greeted_at
        self._show = show
        self._say = say
        self._night = night
        self._clock = clock
        self._lock = threading.Lock()
        self.enabled = True
        self.muted = False
        self.quiet = False
        self._pending: tuple[str, float] | None = None
        self._last_card: tuple[str, float] | None = None
        self._asleep = asleep
        self._wake = wake
        self._sleep = sleep
        self._wake_started: float | None = None
        self._outcome: dict | None = None

    def apply_settings(self, values: Mapping[str, Any]) -> None:
        for key, attr in (
            (ANNOUNCE_ENABLED_KEY, "enabled"),
            (MUTED_KEY, "muted"),
            (QUIET_KEY, "quiet"),
        ):
            value = values.get(key)
            if isinstance(value, bool):
                setattr(self, attr, value)

    def refusal(self, urgent: bool) -> str | None:
        """The word for why it would not be said now, or None."""
        if not self.enabled:
            return "disabled"
        if self.muted:
            return "muted"
        if self.quiet:
            return "quiet"
        if self._night() and not urgent:
            return "night"
        return None

    def handle(self, payload: dict) -> dict:
        """The hub's ``announce`` command. Answers {status: delivered | refused, reason?}."""
        text = clean_text(payload.get("text"))
        if not text:
            return {
                "status": "refused",
                "reason": "empty",
                "error": "The announcement had no words. Send the text to say, then try again.",
            }
        urgent = payload.get("urgent") is True
        why = self.refusal(urgent)
        if why is not None:
            if why in {"muted", "quiet", "night"}:
                self._tell_missed(text)
            return {"status": "refused", "reason": why}
        card = self._card_text(text, payload.get("card_kind") or payload.get("kind"), urgent)
        try:
            if card is not None:
                self._show(card)
        except Exception:
            logger.warning("announcement card could not be shown", exc_info=True)
            return {
                "status": "refused",
                "reason": "unreachable",
                "error": "The robot did not answer. Check that it is on and connected, "
                "then send it again.",
            }
        with self._lock:
            self._outcome = None
            self._wake_started = None
            self._pending = (text, self._clock() + SPEAK_FOR_S)
        return {"status": "delivered"}

    _CODES = {"disabled": "disabled", "muted": "muted", "quiet": "muted", "night": "quiet_hours", "empty": "empty"}

    def handle_and_wait(self, payload: dict) -> dict:
        """The hub's ``announce`` with its real answer: waits (bounded) until the line is said or refused."""
        answer = self.handle(payload)
        if answer.get("status") == "refused":
            reason = str(answer.get("reason", "busy"))
            return {**answer, "result": "refused:" + self._CODES.get(reason, "busy")}
        end = self._clock() + SPEAK_FOR_S + WAKE_FOR_S + 1.0
        while self._clock() < end:
            with self._lock:
                outcome = self._outcome
            if outcome is not None:
                return {**answer, **outcome}
            self._sleep(ANSWER_POLL_S)
        return {**answer, "result": "refused:busy"}

    def _finish(self, result: str, heard: bool | None = None) -> None:
        outcome: dict = {"result": result}
        if heard is not None:
            outcome["heard_by_someone"] = heard
        with self._lock:
            self._pending = None
            self._outcome = outcome
            self._wake_started = None

    def _clear_stale_card(self) -> None:
        last = self._last_card
        if last is None or not self._clear_works or self._clear is None:
            return
        if self._clock() - last[1] < CARD_HOLD_S:
            return
        self._last_card = None  # asked once for this card, whatever the answer
        try:
            self._clear()
        except Exception:
            self._clear_works = False
            logger.info("the unit has no card.clear tool yet; stale cards stay until someone presses OK")

    def _card_text(self, text: str, kind: object, urgent: bool) -> str | None:
        """The words for the card, or None when the card would repeat or pile onto one still on the screen."""
        now = self._clock()
        last = self._last_card
        if last is not None:
            seen_text, seen_at = last
            if seen_text == text and now - seen_at < SAME_CARD_S:
                return None
            if not urgent and now - seen_at < CARD_GAP_S:
                return None
        self._last_card = (text, now)
        label = CARD_LABELS.get(kind) if isinstance(kind, str) else None
        return f"{label}: {text}" if label else text

    def tick(self) -> None:
        """Say the line once the robot is free; call about once a second."""
        self._clear_stale_card()
        with self._lock:
            pending = self._pending
        if pending is None:
            return
        text, until = pending
        now = self._clock()
        if now > until:
            self._finish("refused:wake_failed" if self._wake_started is not None and self._asleep() else "refused:busy")
            self._tell_missed(text)  # the moment passed and it was never said
            return
        # The one gate: speaking means awake. Wake first, confirm, then speak.
        try:
            asleep = bool(self._asleep())
        except Exception:
            asleep = False
        try:
            tucked = bool(self._tucked())
        except Exception:
            tucked = True  # unsure: the safe answer is never to move
        if asleep and tucked:
            asleep = False  # speak from the tucked pose; no wake motion, no head move
        if asleep:
            if self._wake_started is None:
                self._wake_started = now
                with self._lock:
                    if self._pending == pending:
                        self._pending = (text, until + WAKE_FOR_S)  # the wake time does not eat the time to speak
                try:
                    self._wake()
                except Exception:
                    logger.warning("the body could not wake to speak", exc_info=True)
                    self._finish("refused:wake_failed")
                    self._tell_missed(text)
                    return
            elif now - self._wake_started >= WAKE_FOR_S:
                logger.info("the body did not wake in %.0f s: not speaking (wake_failed)", WAKE_FOR_S)
                self._finish("refused:wake_failed")
                self._tell_missed(text)
                return
            return  # still waking: try again on the next tick, never speak yet
        try:
            said = self._say(text)
        except Exception:
            logger.warning("announcement could not be spoken", exc_info=True)
            said = False
        if said:
            try:
                if not tucked:
                    self._wake()  # restart the rest clock: the body does not doze off mid-sentence or right after
            except Exception:
                logger.debug("rest clock restart failed", exc_info=True)
            try:
                view = self._in_view()
            except Exception:
                view = None
            if view is False:
                self._tell_missed(text)  # said aloud, but nobody was there to hear it
            shown = self._greeted_at()
            if shown is not None and self._clock() - shown <= GREET_NOD_WINDOW_S:
                try:
                    self._nod()
                except Exception:
                    logger.warning("the greeting nod could not be shown", exc_info=True)
            self._finish("said", view)

    def _tell_missed(self, text: str) -> None:
        try:
            self._missed("announcement", text, time.time())
        except Exception:
            logger.warning("the missed list could not be updated", exc_info=True)

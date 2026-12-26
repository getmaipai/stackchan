"""Home's wordless gesture command (``notify_gesture``) on a StackChan.

The names and the hold reasons are commons ``maipai_bot_host.presence.notify_gesture`` (capability motion). This module only
gives the rule this unit's facts (asleep, held in a hand, fallen or stopped, quiet hours) and asks the body for the cue it picked.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from maipai_bot_host.presence import notify_gesture as _shared

logger = logging.getLogger(__name__)

CUES = _shared.CUES


def handle(
    payload: Any,
    *,
    render: Callable[[str], bool],
    asleep: bool,
    handled: bool,
    faulted: bool,
    quiet_hours: bool,
) -> dict[str, str]:
    """Answer a notify_gesture: ``{"result": "ran"}`` when the head played the cue, else ``{"result": "held:<why>"}``. Never raises."""
    cue, why = _shared.decide(payload, has_body=True, asleep=asleep, handled=handled, faulted=faulted, quiet_hours=quiet_hours)
    if why is None:
        try:
            if not render(cue):
                why = "the head is busy"  # a dance, a held pose or the head-motion gate refused it
        except Exception:
            logger.warning("StackChan could not play the %s gesture; it plays again on Home's next one", cue, exc_info=True)
            why = "the head could not move"
    if why is not None:
        logger.info("gesture: %s held, %s", cue, why)
        return {"result": f"held:{why}"}
    logger.info("gesture: %s ran", cue)
    return {"result": "ran"}

"""Spoken volume control for the StackChan: the words and the steps are the shared ones (``maipai_bot_host.speech.volume_command``).

This module is the seam: StackChan's step of one "louder" is 15, its own name is ignored like "please", and the level is read
from the firmware's ``self.get_device_status`` and set through ``self.audio_speaker.set_volume``. The firmware keeps the level
across reboots.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any

from maipai_bot_host.speech import volume_command as _shared
from maipai_bot_host.speech.volume_command import (  # noqa: F401  (the names the host imports from here)
    DEFAULT_LEVEL,
    MAX_LEVEL,
    MIN_LEVEL,
    VolumeCommand,
    confirmation,
)

STEP = 15
_NAMES = ("stack ?chan",)
FILLERS = re.compile(r"\b(" + "|".join((*_shared.FILLER_WORDS, *_NAMES)) + r")\b")
level_in = _shared.level_in


def parse_volume_command(text: str) -> VolumeCommand | None:
    return _shared.parse_volume_command(text, names=_NAMES)


def next_level(current: int, command: VolumeCommand) -> int:
    return _shared.next_level(current, command, STEP)


class VolumeControl(_shared.VolumeControl):
    """Reads and sets the speaker level through the device client's tool calls."""

    def __init__(
        self,
        call: Callable[[str, dict[str, object]], object],
        set_volume: Any,
        on_set: Callable[[int, VolumeCommand], None] | None = None,
    ) -> None:
        super().__init__(lambda: _level_from_status(call("self.get_device_status", {})), set_volume, on_set, step=STEP)


def _level_from_status(status: object) -> int | None:
    if isinstance(status, str):
        try:
            status = json.loads(status)
        except ValueError:
            return None
    if not isinstance(status, Mapping):
        return None
    speaker = status.get("audio_speaker")
    if isinstance(speaker, Mapping):
        value = speaker.get("volume")
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100:
            return value
    return None

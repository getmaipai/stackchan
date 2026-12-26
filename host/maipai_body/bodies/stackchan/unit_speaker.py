"""The one owner of each unit's speaker (capability `speaker_lease`, gap report item 8).

Commons `speech/speaker_lease.py` holds the policy: safety lines beat Home's spoken turn, which beats cues and canned lines, and a
lower sound is dropped, never mixed. This file is the unit's half: one lease file per unit (each unit has its own loudspeaker), and
the two places the host decides what a unit says: a reply being sent holds the lease as Home's turn, and a cue line asks first.
The unit's own firmware tones (charged, back online) play on the unit and are outside this lease (docs/dev/hardware-fit.md).
"""

from __future__ import annotations

import os
import re
import tempfile

from maipai_bot_host.speech.speaker_lease import HOME, OTHER, SAFETY, Speaker

__all__ = ["HOME", "OTHER", "SAFETY", "UnitSpeakers"]


class UnitSpeakers:
    def __init__(self, directory: str | None = None) -> None:
        self.directory = directory or tempfile.gettempdir()
        self._speakers: dict[str, Speaker] = {}

    def speaker_at(self, path: str) -> Speaker:
        return Speaker(path=path)

    def for_device(self, device_id: str) -> Speaker:
        """The unit's speaker; the same object each time."""
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", device_id or "unit")
        if safe not in self._speakers:
            self._speakers[safe] = self.speaker_at(os.path.join(self.directory, f"maipai-stackchan-speaker-{os.getpid()}-{safe}.json"))
        return self._speakers[safe]

    def cue_allowed(self, device_id: str) -> bool:
        """True when a cue or canned line may be sent now: nothing of equal or higher priority holds the unit's speaker."""
        return not self.for_device(device_id).busy()

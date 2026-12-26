"""The robot never takes its own voice for a person (capability `self_voice_guard`, gap report item 1).

The shared `SelfVoiceGuard` (commons `speech/self_voice.py`) compares what the robot played with what the microphone heard. This
file is the unit's half of the seam: it turns the 24 kHz reply the host sends into the 16 kHz blocks the guard expects, stamps each
at the time the unit plays it, and silences the uplink while the guard says the unit is hearing itself. Nothing audible is kept:
the guard keeps six numbers per 20 ms in memory.

The unit's loudspeaker echo reaches the host almost unchanged (the speaking-time uplink is the robot's own voice, docs/dev/hardware-fit.md),
so the host already drops the uplink while a reply plays and for a short tail after it. This guard covers what is left: a late echo,
a room that rings, and a replay of the robot's voice from some other speaker.
"""

from __future__ import annotations

import logging
import threading

import numpy as np
from maipai_bot_host.speech.self_voice import FRAME, RATE, SelfVoiceGuard
from scipy.signal import resample_poly

LOG = logging.getLogger(__name__)
OUT_RATE = 24000
INT16 = 32768.0  # the guard's loudness floor is in 16 bit units


class UnitSelfVoice:
    def __init__(self) -> None:
        self.guard = SelfVoiceGuard()
        self.silenced_blocks = 0
        self._lock = threading.Lock()
        self._was_active = False

    def played(self, block, at: float) -> None:
        """One 24 kHz block of the reply, which the unit starts playing at ``at`` (monotonic seconds)."""
        samples = np.asarray(block, dtype=np.float32)
        if not samples.size:
            return
        narrow = resample_poly(samples, RATE, OUT_RATE).astype(np.float32) * INT16
        with self._lock:
            for k in range(len(narrow) // FRAME):
                self.guard.played(narrow[k * FRAME : (k + 1) * FRAME], at + k * FRAME / RATE)

    def hear(self, samples, now: float):
        """The 16 kHz uplink samples that ended at ``now``: the same samples, or silence of the same length while it is the robot's voice.

        Whole 20 ms blocks are judged; a short tail (the decoder gives 60 ms at a time, so there is normally none) passes untouched."""
        out = np.array(samples, dtype=np.float32, copy=True)
        whole = len(out) // FRAME
        begin = now - len(out) / RATE
        with self._lock:
            for k in range(whole):
                block = out[k * FRAME : (k + 1) * FRAME]
                if self.guard.heard(block * INT16, begin + (k + 1) * FRAME / RATE):
                    self.silenced_blocks += 1
                    block[:] = 0.0
            active = self.guard.active(now)
            if active and not self._was_active:
                LOG.info("self voice: the uplink matches what the robot just played, so that stretch is not sent on")
            self._was_active = active
        return out

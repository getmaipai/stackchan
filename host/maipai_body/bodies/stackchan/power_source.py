"""The unit's battery reading in the shape the shared power panel reads (``maipai_bot_host.power_panel``).

The light wiring already reads the unit's battery once a minute (``light_wiring.py``); it hands each good reading to ``note``. The
shared panel calls ``read`` through ``seams.set_power_source``. Nothing here asks the unit, so the panel costs no extra call.
With several units on one host the panel shows the unit that reported last. Placement: body (this robot's battery tool).
"""

from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.Lock()
_latest: dict[str, Any] | None = None


def note(percent: int, charging: bool, low: bool, now: float | None = None) -> None:
    """One good battery reading: percent 0 to 100, whether it charges, and the light's own confirmed low flag."""
    global _latest
    record = {
        "state": "plugged" if charging else "low" if low else "battery",
        "battery_level": max(0, min(100, int(percent))) / 100.0,
        "updated_at": time.time() if now is None else now,
    }
    with _lock:
        _latest = record


def read() -> dict[str, Any] | None:
    """The last reading, or None before the first one. The shared panel marks an old reading as unknown by itself."""
    with _lock:
        return dict(_latest) if _latest is not None else None


def clear() -> None:
    global _latest
    with _lock:
        _latest = None

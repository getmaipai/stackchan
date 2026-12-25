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


# A full battery stops charging while the cable is still in, so "not charging" alone is not "on battery".
FULL_PERCENT = 95  # the charger only stops by itself near full
DROP_PERCENT = 2  # a unit that really runs on its battery falls this far below the level it stopped charging at
_held_percent: int | None = None


def on_cable(percent: int, charging: bool, cable: object = None) -> bool:
    """Whether the unit is on its cable, from one battery reading.

    Firmware that says so itself (``on_cable`` in its battery answer) is believed. Otherwise charging means the cable is in, and
    a unit that stopped charging near full stays "on cable" until its level falls ``DROP_PERCENT`` below where charging
    stopped: before this, Home showed a plugged-in robot as "on battery" each time the charger rested (2026-12-24)."""
    global _held_percent
    with _lock:
        if isinstance(cable, bool):
            _held_percent = None
            return cable
        if charging:
            _held_percent = int(percent)
            return True
        if _held_percent is not None and _held_percent >= FULL_PERCENT and percent > _held_percent - DROP_PERCENT:
            return True
        _held_percent = None
        return False


def note(percent: int, charging: bool, low: bool, now: float | None = None) -> None:
    """One good battery reading: percent 0 to 100, whether it is on its cable, and the light's own confirmed low flag."""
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
    global _latest, _held_percent
    with _lock:
        _latest = None
        _held_percent = None

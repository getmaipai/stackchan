# Placement: host (StackChan's part of the shared Network page: the unit's own network test, for every paired robot)
"""What only StackChan adds to the shared Network page (commons ``maipai_bot_host.network_page``).

The shared page lists the host's own checks and the robots. This module adds one more step per paired robot: the robot's own network test
(``self.network.test``, asked through ``unit_extras.network_test``), in plain words. A robot that cannot be asked gives the plain sentence
the extras already return (what went wrong and what to do). The away connection stays StackChan's own tab on the Wi-Fi page, so the shared away
card is not used here (``away`` is None)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from maipai_bot_host import network_page

_STATE = {"ok": "ok", "warn": "warn", "fail": "fail", "failed": "fail", "bad": "fail"}


def _backend() -> Any:
    from maipai_body.settings_hooks import backend

    return backend()


SLOW = "did not answer. Check that it is on and on the same network, then run the check again."


def _one(backend: Any, device_id: str, record: Any) -> list[dict[str, str]]:
    name = str(record.get("name") or device_id) if isinstance(record, dict) else str(device_id)
    try:
        result = backend.extras.network_test(device_id)
    except Exception:  # one robot that cannot be asked must never stop the page: it gets one plain line
        return [{"state": "fail", "line": f"{name}: {SLOW}"}]
    steps = result.get("steps") if isinstance(result.get("steps"), list) else []
    bad = [s for s in steps if isinstance(s, dict) and _STATE.get(str(s.get("state")), "warn") != "ok"]
    line = str(result.get("summary") or "").strip()
    if not line:
        return []
    failed = result.get("ok") is False or any(_STATE.get(str(s.get("state")), "warn") == "fail" for s in bad)
    out = [{"state": "fail" if failed else ("warn" if bad else "ok"), "line": f"{name}: {line}"}]
    return out + [{"state": _STATE.get(str(s.get("state")), "warn"), "line": f"{name}: {s.get('line', '')}"} for s in bad if s.get("line")]


def read() -> dict[str, Any]:
    """One step per paired robot from its own network test, asked all at once (each call has the unit tools' own timeout); the shared page adds the rest."""
    backend = _backend()
    devices = sorted(backend.devices().items())
    if not devices:
        return {"checks": [], "away": None}
    with ThreadPoolExecutor(max_workers=min(8, len(devices))) as pool:
        groups = list(pool.map(lambda item: _one(backend, item[0], item[1]), devices))
    return {"checks": [step for group in groups for step in group], "away": None}


assert network_page.CAPABILITY == "network_page"  # the capability this body declares for it (maipai_body/__init__.py)

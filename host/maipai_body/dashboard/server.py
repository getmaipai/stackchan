"""The dashboard server of this bot: the shared one (``maipai_bot_host.dashboard.server``) that keeps its pairing store as ``pairing_store``.

The pairing routes, the pairing page, the nav link and the picture upload cap are this bot's ``DashboardHooks`` (``stackchan_dashboard.py``).
"""

from __future__ import annotations

from typing import Any

from maipai_bot_host.dashboard.server import DashboardServer as _SharedDashboardServer
from maipai_bot_host.hal.seam import BodyProfile

from maipai_body import expression as _expression  # noqa: F401  (registers every body's renderer and expression hooks)


class DashboardServer(_SharedDashboardServer):
    def __init__(
        self,
        client: Any,
        profile: BodyProfile,
        *,
        host: str = "127.0.0.1",
        port: int = 8050,
        state_hz: float = 10.0,
        pairing_store: Any = None,
        settings: Any = None,
        extras: dict[str, Any] | None = None,
    ) -> None:
        parts = dict(extras) if extras is not None else {}
        if pairing_store is not None:
            parts["pairing_store"] = pairing_store
        elif "pairing_store" not in parts:
            from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

            parts["pairing_store"] = PairingStore()
        super().__init__(client, profile, host=host, port=port, state_hz=state_hz, settings=settings, extras=parts)
        self.pairing_store = self.extras["pairing_store"]

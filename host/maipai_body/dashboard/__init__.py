"""EXPR-05: the body-agnostic web dashboard, this bot's part.

The server, the launcher and the page logic are shared (``maipai_bot_host.dashboard``). This package holds what only StackChan adds:
its pairing routes and page, its page files and its body (``stackchan_dashboard.py``), and a ``DashboardServer`` that also keeps its pairing store
as ``pairing_store``. ``DashboardServer`` loads on first use.
"""

from __future__ import annotations

from typing import Any

__all__ = ["DashboardServer"]


def __getattr__(name: str) -> Any:
    if name == "DashboardServer":
        from .server import DashboardServer

        return DashboardServer
    raise AttributeError(name)

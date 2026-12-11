"""How the host builds the one interpreter from robot.toml: the owner's model, the route, the start language. One object per process,
shared by the brain's handler and the dashboard, so the switch the person presses is the switch the turn reads."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from maipai_packages.interpreter.core import Interpreter, bind_captions

_SHARED: Interpreter | None = None


def shared() -> Interpreter | None:
    return _SHARED


def reset() -> None:
    global _SHARED
    _SHARED = None


def _route_from(config, config_path: Callable[[], Path] | None = None):
    def route() -> str:
        if getattr(config, "brain", "llm") == "home":
            return "home"
        try:
            if config_path is None:
                return "own"
            from maipai_bot_host import brain_route

            return "stock" if brain_route.read(config_path()) == "stock" else "own"
        except Exception:
            return "own"

    return route


def configure(config, captions: Any = None, config_path: Callable[[], Path] | None = None) -> Interpreter:
    """The interpreter for this host: made once, reused by every later call.

    The bot passes what the package cannot import: `captions` (its caption tools, see `bind_captions`) and `config_path`
    (a callable giving the file that records the chosen brain route; without it the route is the own model)."""
    global _SHARED
    if captions is not None:
        bind_captions(captions)
    if _SHARED is not None:
        return _SHARED
    from maipai_packages.interpreter.model import chat_function

    try:
        ask = chat_function(config.llm.url, getattr(config.llm, "model", "") or "", getattr(config.llm, "api_key_env", "") or "")
    except ValueError:
        ask = None  # no model yet: the page says to choose a brain
    _SHARED = Interpreter(ask, route=_route_from(config, config_path), target=config.packages.interpreter.target_language)
    return _SHARED

# ruff: noqa: E501
"""One Home Assistant switch for a Shortcuts button: toggle a light, switch, fan or input boolean.

The package is used only while ``[packages.home_assistant] enabled`` is true in robot.toml; with it off the button is sent grayed and a press does nothing.
The connection is built from the same settings the spoken requests use and is rebuilt when they change."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from maipai_packages.home_assistant.client import HomeAssistant


class ShortcutToggle:
    def __init__(self, load_config: Callable[[], Any], child_present: Callable[[], bool] | None = None, client_factory: Callable[..., HomeAssistant] = HomeAssistant) -> None:
        self._load, self._child_present, self._factory = load_config, child_present, client_factory
        self._client: HomeAssistant | None = None
        self._key: tuple[Any, ...] | None = None

    def _config(self) -> Any | None:
        try:
            config = self._load().packages.home_assistant
        except Exception:
            return None
        return config if config.enabled and config.url else None

    def enabled(self) -> bool:
        return self._config() is not None

    def toggle(self, entity: str) -> str:
        """Toggle one entity; returns what Home Assistant did in a few words, or raises HomeAssistantError with what to fix."""
        config = self._config()
        if config is None:
            raise RuntimeError("Home Assistant is off. Turn it on under [packages.home_assistant] in robot.toml.")
        key = (config.url, config.token_env, config.allow_plain_http)
        if self._client is None or key != self._key:
            self._client = self._factory(config.url, token_env=config.token_env, allow_plain_http=config.allow_plain_http, child_present=self._child_present)
            self._key = key
        return self._client.toggle(entity)

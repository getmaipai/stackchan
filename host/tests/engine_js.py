"""The shared settings page modules of the framework (``maipai_bot_host.settings_ui``) as this bot's page gets them: the tokens (``__API__`` is /api/stackchan, ``__LANG__``) are filled.
Tests that read a shared module's script use ``module("brainwiz")`` instead of the old copy in this repo. Placement: host test helper."""
from __future__ import annotations

from types import SimpleNamespace

from maipai_bot_host import settings_ui
from maipai_bot_host.settings_ui import shell
from maipai_body.settings_ui_table import table


def module(name: str, lang: str = "en") -> SimpleNamespace:
    """``.CSS`` and ``.JS`` of one shared module, filled for ``lang``."""
    real = settings_ui.shared(name)[0]
    values = shell.tokens(table(), lang)
    js = getattr(real, "js", None)
    return SimpleNamespace(CSS=shell.fill(str(getattr(real, "CSS", "")), values), JS=shell.fill(js() if callable(js) else str(real.JS), values), module=real)

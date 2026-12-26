"""StackChan draws on its own device, so it carries no motion kit and none of Reachy's renderer."""

from __future__ import annotations

import importlib.util

import maipai_body.expression  # noqa: F401  (registers the hooks)
from maipai_bot_host import seams


def test_stackchan_hooks_carry_no_motion_kit():
    hooks = seams.expression_hooks["stackchan"]
    assert hooks.motion is None
    assert hooks.renders_on_device is True


def test_the_reachy_motion_files_are_gone():
    for name in ("motion_worker", "envelope", "reachy_mini_renderer"):
        assert importlib.util.find_spec(f"maipai_body.expression.{name}") is None

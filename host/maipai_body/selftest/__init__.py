"""BOT-SELF-TEST-01, this robot's part: its seven checks and their context.

The runner, the report and ``checks()`` are shared (``maipai_bot_host.selftest``); this package only holds what reads the StackChan.
``maipai_body/__init__.py`` registers ``stackchan_wiring.registered_checks`` with ``seams.set_selftest_checks``.
"""

from maipai_body.selftest.stackchan import StackChanSelfTestContext, stackchan_checks

__all__ = ["StackChanSelfTestContext", "stackchan_checks"]

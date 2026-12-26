"""BEHAVIOR-PARITY-FRESH: the committed behavior table is the one commons generates (docs/design/behavior-parity.md).

When this fails, a bot or commons changed a behavior's status. Regenerate and commit:
    python -m maipai_bot_host.behavior_table --out docs/design/behavior-parity.md
Update the bot's entry in commons `bot-host/behaviors/declarations/` first when a behavior is now built.
"""

from __future__ import annotations

from pathlib import Path

import pytest

TABLE = Path(__file__).resolve().parents[2] / "docs" / "design" / "behavior-parity.md"


def test_committed_behavior_table_matches_the_generated_one():
    bt = pytest.importorskip(
        "maipai_bot_host.behavior_table",
        reason="the pinned maipai-bot-host is older than 0.82.0; bump the pin to turn this check on",
    )
    assert TABLE.read_text(encoding="utf-8") == bt.generate(), (
        "docs/design/behavior-parity.md is out of date. Run: python -m maipai_bot_host.behavior_table --out docs/design/behavior-parity.md"
    )

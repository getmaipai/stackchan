"""This bot's body table: the rows ``maipai_bot_host.bodies.registry.selected`` chooses from, by `MAIPAI_BODY`.

The mechanism is shared (``register_bodies``, ``selected``); only the rows are this bot's. A third robot is one row here and a profile in
its own package. Imported by ``maipai_body/__init__.py``, so the table is set before anything asks which body this process serves.
"""

from __future__ import annotations

from maipai_bot_host.bodies.registry import BodyEntry, register_bodies

DEFAULT_BODY = "reachy_mini"

BODIES: tuple[BodyEntry, ...] = register_bodies(
    (
        BodyEntry("reachy_mini", ("reachy_mini", "reachy-mini", "reachy"), hosted=False),
        BodyEntry("stackchan", ("stackchan", "fake"), hosted=True),
    ),
    default=DEFAULT_BODY,
)

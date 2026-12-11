"""Helpers that lived in test_offer.py before its tests moved to bot-host."""

from __future__ import annotations


class ScriptedEngine:
    """Returns the queued tag on the next accepted block."""

    def __init__(self) -> None:
        self.tags: list[str] = []
        self.begins = 0

    def begin(self) -> None:
        self.begins += 1

    def accept(self, block):
        return self.tags.pop(0) if self.tags else None

    def finish(self):
        return None

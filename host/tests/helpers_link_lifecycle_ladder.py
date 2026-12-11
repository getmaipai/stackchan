"""Helpers that lived in test_link_lifecycle_ladder.py before its tests moved to bot-host."""

from __future__ import annotations

from tests.helpers_link_lifecycle import _FakeClient


class _AddressClient(_FakeClient):
    """The fake, plus the per-address redeem the walk uses."""

    def __init__(self, answering: set[str]) -> None:
        super().__init__()
        self.answering = answering
        self.refreshed_at: list[str | None] = []
        self.last_refresh_error: str | None = None
        self.address_book: list[dict] = []
        self.fetch_calls = 0

    def fetch_hub_endpoints(self, base_url=None):
        self.fetch_calls += 1
        return self.address_book

    def refresh(
        self, base_url: str | None = None, persist: bool = True, instance_id: str | None = None
    ) -> bool:
        self.refreshed_at.append(base_url)
        url = base_url or "http://192.0.2.10:80"
        ok = url in self.answering
        self.last_refresh_error = None if ok else "unreachable: ConnectTimeout"
        return ok

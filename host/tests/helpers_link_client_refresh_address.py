"""Helpers that lived in test_link_client_refresh_address.py before its tests moved to bot-host."""

from __future__ import annotations

from maipai_bot_host.link.store import HubPairing, PairingStore


def _store(tmp_path, base_url: str) -> PairingStore:
    store = PairingStore(tmp_path / "pairing.json")
    store.save(
        HubPairing(
            base_url=base_url,
            device_token="tok-123",
            hub_instance_id="hub-test",
            fingerprint="hub-test",
        )
    )
    return store

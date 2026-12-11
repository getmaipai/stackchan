"""Helpers that lived in test_link_lifecycle.py before its tests moved to bot-host."""

from __future__ import annotations

import threading
import time

from maipai_bot_host.link.client import PairingResult
from maipai_bot_host.link.lifecycle import LinkLifecycle
from maipai_bot_host.link.store import HubPairing


class _FakeClient:
    """A `HubLinkClient`-shaped fake: scripted results, call counts."""

    def __init__(self) -> None:
        self.request_code_calls = 0
        self.request_code_capabilities = None
        self.await_approval_calls = 0
        self.refresh_calls = 0
        self.refresh_results: list[bool] = [True]
        self.request_code_result = _pending()
        self.await_approval_result: PairingResult | Exception = _result()

    def request_code(self, address, *, label, capabilities=None):
        self.request_code_calls += 1
        self.request_code_capabilities = capabilities
        return self.request_code_result

    def await_approval(self, pending):
        self.await_approval_calls += 1
        if isinstance(self.await_approval_result, Exception):
            raise self.await_approval_result
        return self.await_approval_result

    def refresh(self) -> bool:
        self.refresh_calls += 1
        if len(self.refresh_results) > 1:
            return self.refresh_results.pop(0)
        return self.refresh_results[0]


def _pending():
    from maipai_bot_host.link.client import PendingCode

    return PendingCode(
        base_url="http://192.0.2.10:80",
        fingerprint="hub-test",
        code="AB12CD",
        poll_token="poll-xyz",
        hub_instance_id="hub-test",
    )


def _result():
    return PairingResult(
        pairing=HubPairing(
            base_url="http://192.0.2.10:80",
            device_token="tok-123",
            hub_instance_id="hub-test",
            fingerprint="hub-test",
        ),
        code="AB12CD",
    )


def _run_until(lifecycle: LinkLifecycle, condition, timeout_s: float = 2.0) -> threading.Event:
    stop_event = threading.Event()
    thread = threading.Thread(target=lifecycle.run, args=(stop_event,), daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if condition():
            break
        time.sleep(0.01)
    stop_event.set()
    thread.join(timeout=2.0)
    return stop_event

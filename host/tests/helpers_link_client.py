"""Helpers that lived in test_link_client.py before its tests moved to bot-host."""

from __future__ import annotations

import http.server
import json
import threading

import pytest
from maipai_bot_host.link.discovery import HubAddress


class _StandInHub(http.server.BaseHTTPRequestHandler):
    """A scripted stand-in for the three real hub endpoints G4 calls.
    Each test configures the class-level script before starting the
    server; ``poll_responses`` is popped one at a time per /poll call,
    the last entry repeating once exhausted."""

    label_seen: str | None = None
    kind_seen: str | None = None
    capabilities_seen: list | None = None
    pairing_secret_seen: str | None = None
    poll_responses: list[dict] = [
        {"status": "approved", "device_token": "tok-123", "expires_at": "2027-01-01"}
    ]
    redeem_status: int = 200
    redeem_calls: int = 0
    address_book_cookie: str | None = None

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        pass  # silence the default stderr access log

    def _send_json(self, status: int, body, headers: dict[str, str] | None = None) -> None:
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler name
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/auth/quick-connect/code":
            type(self).label_seen = body.get("label")
            type(self).kind_seen = body.get("kind")
            type(self).capabilities_seen = body.get("capabilities")
            type(self).pairing_secret_seen = body.get("pairing_secret")
            self._send_json(200, {"code": "AB12CD", "poll_token": "poll-xyz"})
        elif self.path == "/api/auth/devices/redeem":
            type(self).redeem_calls += 1
            if self.redeem_status != 200:
                self._send_json(self.redeem_status, {"error": "refused"})
            else:
                self._send_json(
                    200, {"success": True}, {"Set-Cookie": "session=hub-session; Path=/"}
                )
        else:
            self._send_json(404, {"error": "not found"})

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler name
        if self.path.startswith("/api/auth/quick-connect/poll"):
            responses = type(self).poll_responses
            next_response = responses.pop(0) if len(responses) > 1 else responses[0]
            self._send_json(200, next_response)
        elif self.path == "/api/devices/me/hub-endpoints":
            type(self).address_book_cookie = self.headers.get("Cookie")
            self._send_json(
                200,
                [
                    {
                        "id": "endpoint-1",
                        "name": "Hub",
                        "url": "http://100.64.1.2:80",
                        "kind": "overlay",
                        "priority": 60,
                        "enabled": True,
                        "source": "detected",
                        "instanceId": "hub-test",
                    }
                ],
            )
        else:
            self._send_json(404, {"error": "not found"})


@pytest.fixture
def stand_in_hub():
    _StandInHub.label_seen = None
    _StandInHub.capabilities_seen = None
    _StandInHub.pairing_secret_seen = None
    _StandInHub.poll_responses = [
        {"status": "approved", "device_token": "tok-123", "expires_at": "2027-01-01"}
    ]
    _StandInHub.redeem_status = 200
    _StandInHub.redeem_calls = 0
    _StandInHub.address_book_cookie = None

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StandInHub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, _StandInHub
    finally:
        server.shutdown()
        thread.join(timeout=2)


def _never_discovers(timeout_s: float) -> HubAddress | None:
    """The default stub for every test in this file: a plain-http
    pairing's own identity check treats "no fresh mDNS answer" as
    inconclusive, not a mismatch (see client.py's own
    `_verify_identity` docstring), so tests that don't care about that
    check can just never answer."""
    return None

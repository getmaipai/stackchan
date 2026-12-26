"""What only StackChan adds to the shared settings server (maipai_bot_host.settings_server).

Registered in ``maipai_body/__init__.py``: the backend the server serves, the larger POST caps for pictures and the dev image
upload, and the pairing route's client address, which the server sets and a client can never send.
"""

from __future__ import annotations

from typing import Any

MAX_DEV_UPLOAD_BODY = 7 * 1024 * 1024  # base64 of the largest dev image (4.1 MB) plus its small signature files
MAX_PICTURE_BODY = 72 * 1024 * 1024  # base64 of the largest picture the host accepts (12 megapixels RGBA)


def body_limit(path: str) -> int | None:
    """The largest POST body for ``path``, or None to use the shared default."""
    if "picture" in path:
        return MAX_PICTURE_BODY
    if path.endswith("/dev/ota/upload"):
        return MAX_DEV_UPLOAD_BODY
    return None


def prepare_body(path: str, body: dict, client_ip: str) -> None:
    """Set the ``_source`` of the pairing routes here, never taken from the client; only those routes read it."""
    if path.endswith("/pairings/code-entry") or path.endswith("/remote-access/pair"):
        body["_source"] = client_ip


def backend() -> Any:
    """The running host's settings backend when it has made one, else a plain one."""
    from maipai_body import app
    from maipai_body.settings_page import SettingsBackend

    if app._SETTINGS_BACKEND:
        return app._SETTINGS_BACKEND[0]
    return SettingsBackend(devices=lambda: {})

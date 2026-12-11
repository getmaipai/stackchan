"""Helpers that lived in test_prints.py before its tests moved to bot-host."""

from __future__ import annotations

from unittest.mock import Mock

import requests
from maipai_bot_host.link.prints import PrintSync
from maipai_bot_host.vision.gallery import FaceGallery

MODEL_ID = "sface-2021dec"


MODEL_SHA = "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"


class _Response:
    def __init__(self, status_code: int, payload: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {"as_of": "2026-09-28T00:00:00Z", "prints": []}

    def json(self) -> dict:
        return self._payload


class _StopAfterWait:
    """Stop after one sync iteration without adding a real interval delay."""

    def is_set(self) -> bool:
        return False

    def __init__(self, results: list[bool] | None = None) -> None:
        self.results = iter(results or [True])

    def wait(self, _timeout: float) -> bool:
        return next(self.results)


def _entry(person_id: str, embedding: list[float], *, model_id=MODEL_ID, model_sha=MODEL_SHA):
    return {
        "id": f"print-{person_id}",
        "person_id": person_id,
        "model_id": model_id,
        "model_sha256": model_sha,
        "embedding": embedding,
    }


def _gallery() -> FaceGallery:
    return FaceGallery(MODEL_ID, MODEL_SHA, threshold=0.5, margin=0.05)


def _sync(responses: list[_Response], *, gallery=None, stop_event=None, wait_results=None):
    session = Mock(spec=requests.Session)
    session.get.side_effect = responses
    event = stop_event or _StopAfterWait(wait_results)
    sync = PrintSync(
        gallery or _gallery(),
        lambda: ("cookie-value", "https://hub.example.test"),
        event,
        session=session,
    )
    return sync, session, event

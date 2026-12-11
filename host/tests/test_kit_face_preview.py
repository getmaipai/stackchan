"""The kit face preview proxy (host/maipai_body/kit_faces.py preview_url, GET /api/stackchan/kitface.png in
settings_page.py): the validation, the built URL, and the route against a tiny fake face server."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

import pytest

from maipai_body.kit_faces import KitFaceError, preview_url
from maipai_body.settings_page import KITFACE, KITFACE_DOWN, SettingsBackend

PNG = b"\x89PNG\r\n\x1a\n" + b"png-bytes"
NOT_PNG = b"not a png"
RECIPE = "atlas-L1"


def _server(body: bytes, status: int = 200) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the base class names it this way
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def base(monkeypatch: pytest.MonkeyPatch) -> str:
    server = _server(PNG)
    url = "http://127.0.0.1:%d" % server.server_address[1]
    monkeypatch.setenv("MAIPAI_DEV_FACE_URL", url)
    yield url
    server.shutdown()
    server.server_close()


def _backend() -> SettingsBackend:
    return SettingsBackend(devices=lambda: {})


def test_the_preview_url_is_built_and_encoded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAIPAI_DEV_FACE_URL", raising=False)
    url = preview_url(RECIPE, "happy", "worried", base="http://127.0.0.1:8795")
    assert url == "http://127.0.0.1:8795/face.png?recipe=atlas-L1&pose=happy&emotion=worried"
    # the values are URL-encoded in the URL that is built (a face name, a pose and an emotion all carry only safe
    # characters, so the encoded URL carries them verbatim)
    url = preview_url(RECIPE, "blink", "crying_tear2", base="http://example.com:1/")
    assert url == "http://example.com:1/face.png?recipe=" + quote(RECIPE, safe="") + "&pose=blink&emotion=crying_tear2"
    # without an argument the base is the environment, then the default
    assert preview_url(RECIPE, "neutral", base=None) == "http://127.0.0.1:8795/face.png?recipe=atlas-L1&pose=neutral"


def test_preview_url_falls_back_to_the_environment_and_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAIPAI_DEV_FACE_URL", raising=False)
    assert preview_url(RECIPE, "neutral").startswith("http://127.0.0.1:8795/face.png?")
    monkeypatch.setenv("MAIPAI_DEV_FACE_URL", "http://127.0.0.1:9911")
    assert preview_url(RECIPE, "neutral").startswith("http://127.0.0.1:9911/face.png?")


def test_validation_refuses_an_unknown_recipe_pose_and_emotion_with_the_plain_sentences() -> None:
    with pytest.raises(KitFaceError) as e:
        preview_url("no-such-face", "neutral")
    assert str(e.value) == "That face does not exist. Pick one from the list."
    with pytest.raises(KitFaceError) as e:
        preview_url(RECIPE, "yawning")
    assert str(e.value) == "That pose does not exist. Pick one from the list."
    with pytest.raises(KitFaceError) as e:
        preview_url(RECIPE, "neutral", "grumpy")
    assert str(e.value) == "That emotion does not exist. Pick one from the list."
    # an alias name is an emotion name
    assert preview_url(RECIPE, "neutral", "wink", base="http://127.0.0.1:8795").endswith("&emotion=wink")


def test_the_route_returns_the_png_bytes_from_the_fake_face_server(base: str) -> None:
    status, content_type, body = _backend().route_get(KITFACE, "en", True, "recipe=%s&pose=happy" % quote(RECIPE))
    assert (status, content_type) == (200, "image/png")
    assert body == PNG
    # the emotion query value is passed through to the URL
    status, _, _ = _backend().route_get(KITFACE, "en", True, "recipe=%s&pose=neutral&emotion=joy" % quote(RECIPE))
    assert status == 200


def test_the_route_is_502_with_the_sentence_when_nothing_listens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAIPAI_DEV_FACE_URL", "http://127.0.0.1:1")  # port 1: nothing listens
    status, content_type, body = _backend().route_get(KITFACE, "en", True, "recipe=%s&pose=happy" % quote(RECIPE))
    assert status == 502 and content_type == "application/json"
    assert json.loads(body) == {"error": KITFACE_DOWN}


def test_the_route_is_403_when_not_local_admin() -> None:
    status, content_type, body = _backend().route_get(KITFACE, "en", False, "recipe=%s" % quote(RECIPE))
    assert status == 403 and content_type == "application/json"
    assert "error" in json.loads(body)


def test_the_route_is_400_for_a_bad_recipe(base: str) -> None:
    status, content_type, body = _backend().route_get(KITFACE, "en", True, "recipe=no-such-face&pose=neutral")
    assert status == 400 and content_type == "application/json"
    assert json.loads(body)["error"] == "That face does not exist. Pick one from the list."


def test_a_non_png_answer_is_a_502(monkeypatch: pytest.MonkeyPatch) -> None:
    server = _server(NOT_PNG)
    monkeypatch.setenv("MAIPAI_DEV_FACE_URL", "http://127.0.0.1:%d" % server.server_address[1])
    try:
        status, content_type, body = _backend().route_get(KITFACE, "en", True, "recipe=%s&pose=happy" % quote(RECIPE))
        assert status == 502 and content_type == "application/json"
        assert json.loads(body)["error"] == KITFACE_DOWN
    finally:
        server.shutdown()
        server.server_close()


def test_every_face_the_picker_offers_has_a_picture_without_any_face_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tiles are shipped files: with nothing listening on the face server port, each offered face still answers a PNG."""
    from maipai_body import kit_faces

    monkeypatch.setenv("MAIPAI_DEV_FACE_URL", "http://127.0.0.1:1")
    offered = [face["id"] for face in kit_faces.faces()]
    assert len(offered) >= 14
    for name in offered:
        status, content_type, body = _backend().route_get(KITFACE, "en", True, "recipe=%s&pose=neutral&emotion=neutral" % quote(name))
        assert (status, content_type) == (200, "image/png"), "%s has no picture; run python3 scripts/gen-face-thumbs.py" % name
        assert body.startswith(b"\x89PNG\r\n\x1a\n")


def test_big_eyes_and_eyes_only_show_the_real_glass_captures() -> None:
    """These two names are what the robot draws as the sprite faces; their tiles are the on-glass captures, not a redraw."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for name, capture in (("bigeyes", "docs/images/on-glass/bigeyes/neutral.png"), ("eyesonly", "docs/images/on-glass/sprites/v3-neutral.png")):
        status, _, body = _backend().route_get(KITFACE, "en", True, "recipe=%s" % name)
        assert status == 200 and body == (root / capture).read_bytes()

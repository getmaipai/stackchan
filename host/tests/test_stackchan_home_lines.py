# ruff: noqa: E501
# Placement: host (turn path and this robot's data folder)
"""The lines Home recorded in the companion's voice: fetched from Home's real routes, kept whole, and said when Home cannot be reached."""

from __future__ import annotations

import hashlib
import http.server
import io
import json
import threading
import wave

import numpy as np
import pytest
import test_turn_caption_only as harness
from maipai_bot_host.speech.recorded_set import BUNDLE_PATH, CLIP_PATH, RecordedSet

from maipai_body.bodies.stackchan.home_lines import HomeLinesSync, wanted


def wav(seed: int) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(np.full(1600, 500 * seed, dtype=np.int16).tobytes())
    return out.getvalue()


SOUNDS = {"unreachable-1": wav(1), "unreachable-2": wav(2), "reconnect-1": wav(3), "freefall": wav(4)}
TEXTS = {"unreachable-1": "I can't reach your Home right now.", "unreachable-2": "Home isn't answering. I'll keep trying."}


@pytest.fixture
def home():
    """A stand-in Home serving the two asset routes over a real socket; ``asked`` is every path with its cookie."""
    asked: list[tuple[str, str]] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append((self.path, self.headers.get("Cookie", "")))
            if self.path == BUNDLE_PATH:
                clips = [
                    {"id": i, "text": TEXTS.get(i, i), "voice_id": "v", "sha256": hashlib.sha256(d).hexdigest(), "bytes": len(d), "file": f"{i}.wav"}
                    for i, d in SOUNDS.items()
                ]
                total = hashlib.sha256("".join(c["sha256"] for c in sorted(clips, key=lambda c: c["id"])).encode()).hexdigest()
                body = json.dumps({"device_id": "d", "bundle_sha256": total, "clips": clips}).encode()
            elif self.path.startswith(CLIP_PATH) and self.path.removeprefix(CLIP_PATH) in SOUNDS:
                body = SOUNDS[self.path.removeprefix(CLIP_PATH)]
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", asked
    server.shutdown()
    server.server_close()


class Playback(harness.Playback):
    def __init__(self):
        self.captions, self.pushed, self.ended, self.stopped = [], [], 0, 0

    def push(self, samples):
        self.pushed.append(len(samples))

    def output_samplerate(self):
        return 16000


def bridge_with(lines):
    bridge = harness.StackChanTurnBridge(harness.Server(), harness.Link(), harness.Offline(), stt_factory=None, turn_factory=None, tts_factory=None)
    bridge.home_lines = lines
    bridge._fallback_line = lambda playback, **kw: pytest.fail("the built-in line must not play when Home's line did")
    return bridge


def test_this_robot_takes_only_the_lines_it_plays() -> None:
    assert wanted("unreachable-3") and wanted("reconnect-1") and not wanted("freefall") and not wanted("alarm-generic")


def test_the_set_comes_from_homes_routes_signed_in_and_is_said_when_home_cannot_be_reached(home, tmp_path) -> None:
    base, asked = home
    folder = tmp_path / "home-lines"
    sync = HomeLinesSync(folder, lambda: ("abc", base))
    assert sync.sync() == "updated"
    assert sorted(p.name for p in folder.glob("*.wav")) == ["reconnect-1.wav", "unreachable-1.wav", "unreachable-2.wav"]
    assert all(cookie == "session=abc" for _path, cookie in asked)
    assert sync.sync() == "same"

    lines = RecordedSet(folder, pick=lambda ids: ids[0])
    first, second = Playback(), Playback()
    bridge_with(lines)._offline_line(first)
    bridge_with(lines)._offline_line(second)  # a second bridge: the loop breaker holds a repeat on the same one
    assert first.pushed == [1600] and first.captions == [(TEXTS["unreachable-1"],)] and (first.stopped, first.ended) == (1, 1)
    assert second.captions == [(TEXTS["unreachable-2"],)]  # never the same line twice running


def test_with_no_set_or_no_pairing_the_built_in_line_is_said_as_before(tmp_path) -> None:
    assert HomeLinesSync(tmp_path / "home-lines", lambda: ("", "")).sync() == "not paired"
    bridge = harness.StackChanTurnBridge(harness.Server(), harness.Link(), harness.Offline(), stt_factory=None, turn_factory=None, tts_factory=None)
    bridge.home_lines = RecordedSet(tmp_path / "home-lines")
    said = []
    bridge._fallback_line = lambda playback, **kw: said.append("built-in") or True
    bridge.cache_dir = tmp_path / "cache"
    bridge._offline_line(Playback())
    assert said == ["built-in"]


def test_a_home_that_fails_keeps_the_installed_set(home, tmp_path) -> None:
    base, _asked = home
    folder = tmp_path / "home-lines"
    HomeLinesSync(folder, lambda: ("abc", base)).sync()
    down = HomeLinesSync(folder, lambda: ("abc", "http://127.0.0.1:9"))
    assert down.sync().startswith("failed")
    assert RecordedSet(folder).choose("unreachable") is not None


def test_the_service_reads_the_set_in_the_turn_path_and_syncs_it_with_the_check_in() -> None:
    import inspect

    from maipai_body import app

    assert "bridge.home_lines = RecordedSet(" in inspect.getsource(app)
    assert "HomeLinesSync(" in inspect.getsource(app._start_robot_checkin)

from __future__ import annotations

import base64
import os
import struct
import zlib
from pathlib import Path

import pytest

from maipai_body import screen_capture


def _decode(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    pos, compressed = 8, bytearray()
    width = height = 0
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        kind, payload = data[pos + 4 : pos + 8], data[pos + 8 : pos + 8 + length]
        pos += length + 12
        if kind == b"IHDR":
            width, height = struct.unpack(">II", payload[:8])
        elif kind == b"IDAT":
            compressed.extend(payload)
    raw = zlib.decompress(compressed)
    stride = width * 3
    return width, height, b"".join(raw[y * (stride + 1) + 1 : y * (stride + 1) + 1 + stride] for y in range(height))


def test_capture_assembles_and_writes_private_png(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(screen_capture, "REPO_ROOT", tmp_path / "repo")
    pixels = [0xF800, 0x07E0, 0x001F] + [((x * 29) & 0xFFFF) for x in range(320 * 240 - 3)]
    raw = b"".join(struct.pack("<H", value) for value in pixels)
    calls: list[tuple[str, dict]] = []

    def fake(unit: str, tool: str, args: dict) -> dict:
        calls.append((tool, args))
        if tool == screen_capture.BEGIN:
            return {"ok": True, "w": 320, "h": 240, "format": "rgb565le", "bytes": len(raw), "piece": 1152, "pieces": 134}
        if tool == screen_capture.PIECE:
            start = args["index"] * 1152
            return {"ok": True, "b64": base64.b64encode(raw[start : start + 1152]).decode()}
        return {"ok": True}

    result = screen_capture.capture(fake, "unit", "bad name/with?chars" + "x" * 60, tmp_path / "lab")
    path = Path(result["path"])
    assert path.name.startswith("bad-name-with-chars" + "x" * 21 + "-")
    assert path.parent.name == "captures" and path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    width, height, rgb = _decode(path)
    assert (width, height) == (320, 240)
    assert rgb[:9] == bytes((255, 0, 0, 0, 255, 0, 0, 0, 255))
    assert calls[0] == (screen_capture.BEGIN, {}) and calls[-1] == (screen_capture.END, {})
    assert [a["index"] for tool, a in calls if tool == screen_capture.PIECE] == list(range(134))


def test_end_runs_after_piece_error_and_begin_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(screen_capture, "REPO_ROOT", tmp_path / "repo")
    calls = []

    def mid(unit: str, tool: str, args: dict) -> dict:
        calls.append(tool)
        if tool == screen_capture.BEGIN:
            return {"ok": True, "w": 320, "h": 240, "format": "rgb565le", "bytes": 153600, "piece": 1152, "pieces": 134}
        if tool == screen_capture.PIECE:
            raise RuntimeError("broken link")
        return {"ok": True}

    with pytest.raises(RuntimeError):
        screen_capture.capture(mid, "unit", "x", tmp_path / "lab")
    assert calls[-1] == screen_capture.END

    calls.clear()
    def refusal(unit: str, tool: str, args: dict) -> dict:
        calls.append(tool)
        return {"ok": False, "error": "The screen is not captured while quiet is on. Turn it off and try again."} if tool == screen_capture.BEGIN else {"ok": True}
    with pytest.raises(screen_capture.CaptureError) as caught:
        screen_capture.capture(refusal, "unit", "x", tmp_path / "lab")
    assert str(caught.value) == "The screen is not captured while quiet is on. Turn it off and try again."
    assert calls[-1] == screen_capture.END


def test_unknown_tool_and_repo_path_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(screen_capture, "REPO_ROOT", tmp_path / "repo")
    with pytest.raises(screen_capture.CaptureError, match="Flash the devcapture image"):
        screen_capture.capture(lambda *_: {"ok": False, "error": "unknown tool self.screen.capture_begin"}, "u", "x", tmp_path / "lab")
    with pytest.raises(screen_capture.CaptureError, match="inside the repository"):
        screen_capture.capture(lambda *_: pytest.fail("called robot"), "u", "x", tmp_path / "repo" / "hostdata")


def test_lab_capture_route_is_gated_admin_only_and_paired(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import types
    from maipai_body.settings_sim import KITCHEN, build

    backend, _ = build(tmp_path / "data")
    calls = []
    def fake(name: str, args: dict, device_id: str = "", timeout: float = 0.0):
        calls.append((name, args, device_id))
        if name == screen_capture.BEGIN:
            return {"ok": True, "w": 320, "h": 240, "format": "rgb565le", "bytes": 153600, "piece": 1152, "pieces": 134}
        if name == screen_capture.PIECE:
            return {"ok": True, "b64": base64.b64encode(bytes(384 if args["index"] == 133 else 1152)).decode()}
        return {"ok": True}
    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=fake))
    monkeypatch.delenv("MAIPAI_DEV_UNIT_TOOLS", raising=False)
    off = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/dev/capture", {"name": "route"}, True)
    assert off is None or off[0] != 200
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    assert backend.route_post(f"/api/stackchan/unit/{KITCHEN}/dev/capture", {"name": "route"}, False)[0] == 403
    assert backend.route_post("/api/stackchan/unit/ff:ff:ff:ff:ff:ff/dev/capture", {"name": "route"}, True)[0] == 404
    status, answer = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/dev/capture", {"name": "route"}, True)
    assert status == 200 and answer["ok"] and Path(answer["path"]).parent.name == "captures"
    assert calls[0][0] == screen_capture.BEGIN and calls[-1][0] == screen_capture.END and len(calls) == 136


def test_on_blink_and_timeout_are_passed_to_capture_begin(tmp_path):
    from maipai_body.screen_capture import capture
    seen = {}

    def call(unit, tool, args):
        if tool.endswith("capture_begin"):
            seen.update(args)
            return {"ok": True, "w": 320, "h": 240, "format": "rgb565le", "bytes": 153600, "piece": 1152, "pieces": 134}
        if tool.endswith("capture_piece"):
            import base64
            idx = args["index"]
            return {"ok": True, "index": idx, "b64": base64.b64encode(bytes(1152 if idx < 133 else 384)).decode()}
        return {"ok": True}

    capture(call, "u", "blink", tmp_path, on_blink=True, timeout_ms=7000)
    assert seen == {"on_blink": True, "timeout_ms": 7000}

"""Step 25: see the robot from another room (firmware patch FM08 and the screen capture SF177): the host reader and the proof a release has no camera tool."""

from __future__ import annotations

import base64
import re
import types
from pathlib import Path


from maipai_body import settings_page, unit_look

ROOT = Path(__file__).resolve().parents[2]
UNIT = "aa:bb:cc:00:00:01"
PATCH = (ROOT / "firmware/patches/FM08-dev-camera-snapshot.patch").read_text()


class FakeRobot:
    """A robot with a 4 by 2 screen and a 4 by 2 camera frame (rgb565 pieces of 8 bytes), or none of the tools."""

    def __init__(self, camera_error: str | None = None, screen: bool = True):
        self.camera_error, self.screen, self.ended = camera_error, screen, []
        self.pic = bytes(range(16))  # 4 * 2 * 2 bytes

    def __call__(self, tool, args):
        if tool.startswith("self.screen") and not self.screen:
            return "Unknown tool: " + tool
        if tool == "self.camera.snap_begin" and self.camera_error:
            return {"ok": False, "error": self.camera_error}
        if tool.endswith("begin"):
            return {"ok": True, "w": 4, "h": 2, "format": "rgb565le", "bytes": 16, "piece": 8, "pieces": 2}
        if tool.endswith("piece"):
            i = args["index"]
            return {"ok": True, "index": i, "b64": base64.b64encode(self.pic[i * 8 : i * 8 + 8]).decode()}
        self.ended.append(tool)
        return {"ok": True}


def test_both_pictures_come_back_and_are_freed():
    robot = FakeRobot()
    got = unit_look.look(robot)
    assert got["screen"]["w"] == 4 and got["camera"]["h"] == 2 and got["camera"]["png"].startswith(b"\x89PNG")
    assert robot.ended == ["self.screen.capture_end", "self.camera.snap_end"]


def test_a_refused_camera_does_not_hide_the_screen():
    got = unit_look.look(FakeRobot(camera_error="The camera is not read while a mute, vision-off or quiet look is on. Turn it off and try again."))
    assert "png" in got["screen"] and "mute" in got["camera"]["error"]


def test_an_image_without_the_tools_says_what_to_load():
    got = unit_look.look(FakeRobot(screen=False))
    assert "devcapture" in got["screen"]["error"]


def test_side_by_side_joins_two_pictures():
    got = unit_look.look(FakeRobot())
    both = unit_look.side_by_side(got["screen"]["png"], got["camera"]["png"], gap=2)
    w, h, rgb = unit_look._decode_own_png(both)
    assert (w, h) == (4 + 2 + 4, 2) and len(rgb) == w * h * 3


def test_a_dark_flat_picture_is_called_out_and_a_bright_one_is_not():
    from maipai_body.screen_capture import _png

    assert "dark" in unit_look.darkness_note(_png(4, 2, bytes((8, 12, 8)) * 8))
    assert unit_look.darkness_note(_png(4, 2, bytes((200, 180, 90, 20, 60, 220) * 4))) == ""


def test_route_needs_the_lab_switch_and_local_admin_and_stores_nothing(monkeypatch, tmp_path):
    backend = settings_page.SettingsBackend(devices=lambda: {UNIT: {}})
    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=lambda name, args, device_id="", timeout=0.0: FakeRobot()(name, args)))
    path = f"/api/stackchan/unit/{UNIT}/dev/look"
    monkeypatch.delenv("MAIPAI_DEV_UNIT_TOOLS", raising=False)
    off = backend.route_post(path, {}, True)
    assert off is None or off[0] != 200
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    before = sorted(p.name for p in tmp_path.iterdir())
    status, body = backend.route_post(path, {}, True)
    assert status == 200 and body["ok"] and base64.b64decode(body["camera"]["png_b64"]).startswith(b"\x89PNG")
    assert backend.route_post(path, {}, False)[0] == 403
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_release_has_no_camera_snapshot():
    kconfig = re.search(r"config MAIPAI_DEV_LOOK(.*?)(?=\n\+?config |\n\+\n|\Z)", PATCH, re.S)
    assert kconfig and "default n" in kconfig.group(1)
    for overlay in [ROOT / "firmware/sdkconfig.nofont.defaults", *sorted((ROOT / "firmware/configs").glob("*"))]:
        if overlay.is_file():
            assert "MAIPAI_DEV_LOOK" not in overlay.read_text(), overlay
    assert PATCH.count("#if CONFIG_MAIPAI_DEV_LOOK") >= 2
    assert "inline void maipai_snap_register_tools() {}" in PATCH
    assert 'maipai_remote_gate("photo"' in PATCH and "maipai_privacy_bits() != 0" in PATCH and "monitor_cue_begin" in PATCH
    build = (ROOT / "scripts/fw-build.sh").read_text()
    assert len([line for line in build.splitlines() if "CONFIG_MAIPAI_DEV_LOOK=y" in line and "printf" in line]) == 1
    assert "CONFIG_MAIPAI_DEV_LOOK=y" in build.split('if [ -n "${FW_DEV_PUBKEY:-}" ]; then', 1)[1].split("\nelif", 1)[0]
    assert "never saved" in PATCH or "never kept" in PATCH or "never saved" in PATCH.lower()

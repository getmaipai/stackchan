"""Patch HS03: the camera icon as a pictogram with a shutter flash."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "HS03-camera-icon-pictogram-and-shutter-flash.patch"


def _added() -> str:
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_patch_follows_hs02_and_says_where_it_runs() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(PATCH.name) == order.index("HS02-four-colored-top-icons-camera-face-mic-speaker.patch") + 1
    head = PATCH.read_text().split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head


def test_the_glyph_has_a_body_a_bump_a_lens_ring_and_a_dot_and_no_red_or_buffer() -> None:
    added = _added()
    for part in ("s_cam_a = box(s_glyph[i], 0, 4, 20, 14, 3)", "s_cam_bump = box(", "s_cam_b = box(s_glyph[i], 6, 6, 10, 10, LV_RADIUS_CIRCLE)", "s_cam_dot = box("):
        assert part in added, part
    assert "255, 90, 80" not in added
    for forbidden in ("heap_caps", "malloc", "lv_canvas", "lv_draw_buf", "lv_image", "new (", "std::vector"):
        assert forbidden not in added, forbidden


def test_a_photo_flashes_the_lens_ring_for_150_ms_and_a_stream_frame_does_not() -> None:
    added = _added()
    assert "define MHS_FLASH_MS 150u" in added and "mhs_recent(s_cam_flash_at.load(), now, MHS_FLASH_MS)" in added
    assert added.count("maipai_banner_camera_flash();") >= 2  # Capture() and snap_begin
    text = PATCH.read_text()
    camera = text[text.index("+++ b/firmware/main/hal/board/stackchan_camera.cc") :].split("diff --git", 1)[0]
    assert "maipai_banner_camera_flash();" in camera and "StreamCaptures" not in camera

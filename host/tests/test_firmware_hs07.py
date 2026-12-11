"""Patch HS07: frames taken to look for a face are not camera pictures (owner bug of 2026-11-26)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "HS07-face-finding-frames-are-not-camera-pictures.patch"


def _added() -> str:
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_patch_is_last_in_the_replay_list_after_the_shutter_and_camera_patches() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    for earlier in ("HS03-camera-icon-pictogram-and-shutter-flash.patch", "EC01-earcons-embedded-and-played.patch"):
        assert order.index(earlier) < order.index(PATCH.name)
    assert "# Placement: unit" in PATCH.read_text().split("diff --git", 1)[0]


def test_the_cue_flash_and_click_wait_for_a_photo_or_a_view_and_a_detect_frame_has_none() -> None:
    added = _added()
    assert "if (mhs_cue_wanted(s_purpose.load(), 1)) {" in added  # the photo path: cue, flash and shutter click are all inside this one test
    block = added.split("if (mhs_cue_wanted(s_purpose.load(), 1)) {", 1)[1].split("}", 1)[0]
    for needed in ("monitor_cue_begin", "maipai_banner_camera_flash", 'maipai_sounds_play("shutter")'):
        assert needed in block, needed
    assert "mhs_cue_wanted(MHS_PURPOSE_VIEW, maipai_remote_active() ? 1 : 0)" in added  # a streamed frame is a view only while someone watches
    assert 'purpose"].value<std::string>() == "detect" ? 0 : 2' in added  # the tool maps detect to the silent purpose, everything else is a photo


def test_the_stock_photo_tool_gains_the_purpose_argument_and_the_host_sends_detect_only_for_silent_frames() -> None:
    assert 'Property("purpose", kPropertyTypeString, std::string("photo"))' in _added()  # photo is the default: a person or the AI asking
    adapter = (ROOT / "host" / "maipai_body" / "bodies" / "stackchan" / "adapter.py").read_text()
    assert 'return self.client.take_photo(purpose="detect")' in adapter and adapter.count("take_photo(purpose=") == 1  # only the silent (ambient) branch

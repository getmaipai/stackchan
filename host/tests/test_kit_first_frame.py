"""Static checks for SF208's first-frame boot path."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware/patches/SF208-kit-first-frame.patch"


def test_boot_installs_kit_before_avatar_setup_and_skips_stock_parts():
    patch = PATCH.read_text()
    display = patch.split("diff --git a/firmware/main/hal/board/stackchan_display.cc", 1)[1].split("\ndiff --git", 1)[0]
    assert display.index("maipai_kitface_boot()") < display.index("auto avatar = std::make_unique<DefaultAvatar>()")
    default = patch.split("diff --git a/firmware/main/stackchan/avatar/skins/default/default.cpp", 1)[1].split("\ndiff --git", 1)[0]
    assert "if (!_headless)" in default
    assert "std::make_unique<DefaultEyes>" in default and "std::make_unique<DefaultMouth>" in default


def test_boot_composes_after_named_short_delay_and_preserves_const_neutral():
    patch = PATCH.read_text()
    kit = patch.split("diff --git a/firmware/main/hal/maipai_kit.cc", 1)[1].split("\ndiff --git", 1)[0]
    assert "kBootComposeDelayMs = 2000" in kit
    assert "-    vTaskDelay(pdMS_TO_TICKS(15000));" in kit
    assert "+    vTaskDelay(pdMS_TO_TICKS(15000));" not in kit
    assert "if (!job.boot) maipai_kitface_clear()" in kit
    assert "saved recipe" in patch and "mbk_show_const_first" in patch


def test_const_frame_ownership_is_read_only_and_replaced_without_free():
    patch = PATCH.read_text()
    face = patch.split("diff --git a/firmware/main/hal/maipai_kitface.cc", 1)[1].split("\ndiff --git", 1)[0]
    start = face.index("+bool maipai_kitface_install_const")
    body = face[start : face.index("\n+}", start)]
    assert "heap_caps_free" not in body and "std::memcpy" not in body
    assert "s_frames[id].compare_exchange_strong(expected, rle)" in body
    assert "old_const" in face and "composed neutral replaced boot const frame" in face
    data = patch.split("diff --git a/firmware/main/hal/maipai_basekit_data.h", 1)[1].split("\ndiff --git", 1)[0]
    for name in ("NEUTRAL", "BLINK", "SLEEPY"):
        assert re.search(rf"\+static const uint8_t MBK_FIRST_{name}\[", data)
        assert f"+static const uint8_t MBK_FIRST_{name}" in data

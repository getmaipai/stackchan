"""SF202 keeps kit privacy frames visible and leaves screen covers to their own UI."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF202-kit-privacy-frames.patch"


def _files() -> dict[str, list[str]]:
    files: dict[str, list[str]] = {}
    current = ""
    for line in PATCH.read_text().splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            files[current] = []
        elif current and not line.startswith("--- "):
            files[current].append(line)
    return files


def test_privacy_frames_replace_the_kit_hide() -> None:
    files = _files()
    core = "\n".join(files["firmware/main/hal/maipai_kitface_core.h"])
    cc_lines = files["firmware/main/hal/maipai_kitface.cc"]
    cc_added = "\n".join(line[1:] for line in cc_lines if line.startswith("+"))
    assert "mkf_privacy_state" in core
    assert "mkf_privacy_state(privacy_bits," in cc_added
    assert re.search(r"state\.(?:muted|quiet|vision_off)\s*=\s*0", cc_added) is None
    assert "const bool screen_cover = maipai_timers_ringing() || maipai_face_clock_visible();" in cc_added
    assert "lv_obj_add_flag(s_root, LV_OBJ_FLAG_HIDDEN)" not in cc_added


def test_privacy_overlays_are_skipped_when_kit_is_ready() -> None:
    display = "\n".join(_files()["firmware/main/hal/board/stackchan_display.cc"])
    assert "if (maipai_kitface_ready())" in display

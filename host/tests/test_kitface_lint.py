"""Keep SF181b's kitface small and keep the PSRAM worker away from flash."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "SF181b-kit-face-owner.patch"
S1C = PATCHES / "SF181c-kit-frames-rle.patch"


def _kit_cc() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for name in ("SF171-face-kit-character-tools.patch", "SF172-kit-flash-on-main-task-boot-loop-safety.patch", "SF175-one-active-look.patch", "SF176-sync-style-push-keeps-kit.patch", PATCH.name):
            subprocess.run(["git", "-C", tmp, "apply", "--include=firmware/main/hal/maipai_kit.cc", str(PATCHES / name)], check=True)
        return (Path(tmp) / "firmware/main/hal/maipai_kit.cc").read_text()


def test_kitface_uses_one_root_and_one_rgb565_image() -> None:
    text = PATCH.read_text()
    start = text.index("diff --git a/firmware/main/hal/maipai_kitface.cc")
    end = text.find("\ndiff --git ", start + 1)
    module = text[start:] if end < 0 else text[start:end]
    assert len(re.findall(r"\blv_(?:obj|image)_create\s*\(", module)) <= 2
    for args in re.findall(r"heap_caps_malloc\s*\(([^;]+)\)", module):
        assert "MALLOC_CAP_SPIRAM" in args and "MALLOC_CAP_INTERNAL" not in args
    assert "setPartsSuppressed(true)" in module
    assert "setPartsSuppressed(false)" in module
    s1c = S1C.read_text()
    added = "\n".join(line[1:] for line in s1c.splitlines() if line.startswith("+"))
    assert "maipai_kitface_canvas" in added
    assert "maipai_kitface_frame_store" in added
    assert "rle16_decode" in added and "s_display[2]" in added
    assert "maipai_kitface_frame_buffer" not in added
    assert "maipai_kitface_frame_ready" not in added
    assert "maipai_kitface_frame_cancel" not in added


def test_kitface_compose_worker_names_no_flash_api() -> None:
    cc = _kit_cc()
    worker = cc[cc.index("// ---- the worker (stack in PSRAM)"):cc.index("// ---- the after-boot compose")]
    for name in ("maipai_assets_", "Settings", "nvs_", "esp_partition"):
        assert name not in worker


def test_s1c_worker_uses_canvas_and_ends_compose_on_every_return() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for name in ("SF171-face-kit-character-tools.patch", "SF172-kit-flash-on-main-task-boot-loop-safety.patch", "SF175-one-active-look.patch", "SF176-sync-style-push-keeps-kit.patch", "SF181b-kit-face-owner.patch", S1C.name):
            subprocess.run(["git", "-C", tmp, "apply", "--include=firmware/main/hal/maipai_kit.cc", str(PATCHES / name)], check=True)
        cc = (Path(tmp) / "firmware/main/hal/maipai_kit.cc").read_text()
    run = cc[cc.index("void run_job("):cc.index("void worker(")]
    assert "maipai_kitface_canvas()" in run and "maipai_kitface_frame_store(frame)" in run
    assert "maipai_kitface_compose_end()" in run
    assert "EndCompose" in run

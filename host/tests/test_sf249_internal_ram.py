"""Budget test for the tall eyes (patch SF249): they must cost no internal RAM.

Measured on the replayed trees of builds 12531 and 12532 (2026-11-25, nofont): the kit face object grew by 6 B of .bss and 8 B of .data (the face variant and the mouth switch),
8 KB of flash code and 1.2 KB of flash rodata (the const state table). Everything that is big lives in PSRAM: the live face object (the player and the shape scratch) and every
part's shape list come from heap_caps with MALLOC_CAP_SPIRAM. This test keeps it that way: the patch adds no internal allocation, no task, no large static array, and the
player stays small."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
SF249 = PATCHES / "SF249-tall-eyes.patch"
SF250 = PATCHES / "SF250-tall-eyes-every-state.patch"
SF251 = PATCHES / "SF251-tall-eyes-dance-gaze.patch"
SF252 = PATCHES / "SF252-tall-eyes-happy-arch.patch"
SF244 = PATCHES / "SF244-bigeye-live-core.patch"
SF246 = PATCHES / "SF246-bigeye-kitface-wiring.patch"

STATIC_ARRAY_LIMIT = 256  # bytes: a non-const file-scope array larger than this would land in .bss or .data (internal RAM)
PLAYER_LIMIT = 640  # bytes: sizeof(twe_t), the only per-face state (PSRAM)


def _added(patch: Path) -> list[str]:
    return [line[1:] for line in patch.read_text().splitlines() if line.startswith("+") and not line.startswith("+++")]


TALL_EYES = (SF249, SF250, SF251, SF252)


def test_no_internal_allocation_added():
    for line in [l for p in TALL_EYES for l in _added(p)]:
        code = re.sub(r"/\*.*?\*/", "", line.split("//")[0])
        if re.search(r"\b(malloc|calloc|realloc|lv_malloc|lv_malloc_zeroed)\s*\(", code) and "SPIRAM" not in code:
            raise AssertionError(f"SF249 allocates without PSRAM: {line.strip()}")
        assert "xTaskCreate" not in code, f"SF249 creates a task: {line.strip()}"
        assert not re.search(r"\bnew\s+\w", code), f"SF249 uses new: {line.strip()}"
        assert "heap_caps_malloc" not in code or "SPIRAM" in code, line


def test_no_large_static_array_added():
    # a non-const array at file scope (no indentation) or a static local: .bss or .data in internal RAM
    for line in [l for p in TALL_EYES for l in _added(p)]:
        code = line.split("//")[0].rstrip()
        m = re.match(r"^(static\s+)?(?!const|constexpr|typedef|enum|struct|return)([A-Za-z_][\w:<>\*]*)\s+(\w+)\[(\d+)\]\s*(=|;)", code) or re.match(
            r"^\s+static\s+(?!const)([A-Za-z_][\w:<>\*]*)\s+(\w+)\[(\d+)\]", code
        )
        if m:
            raise AssertionError(f"SF249 adds a non-const array (internal RAM): {line.strip()}")


def test_big_tables_are_const_and_big_objects_are_psram():
    text = SF249.read_text() + SF250.read_text()
    assert "static inline twe_spec_t twe_spec(int state)" in text, "the state table is one function (flash code), not a RAM array"
    assert re.search(r"static const twe_seqkey_t TWE_SEQ_WAKE_KEYS\[", text), "the sequence keys must be const (flash rodata)"
    assert re.search(r"kTwinBoxes\[\]", text) and "const LiveBox kTwinBoxes" in text
    # the live face object and the parts were already PSRAM only (SF244 and SF246); SF249 keeps using them
    assert re.search(r"heap_caps_calloc\(1, sizeof\(LiveFace\), MALLOC_CAP_SPIRAM", SF246.read_text())
    assert re.search(r"heap_caps_malloc\(sizeof\(mbe_shape_t\) \* \(size_t\)cap, MALLOC_CAP_SPIRAM", SF244.read_text())


@pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")
def test_player_is_small(tmp_path):
    for patch, include in ((SF244, "firmware/main/hal/maipai_bigeye_core.h"), (SF249, "firmware/main/hal/maipai_twineyes_core.h"), (SF250, "firmware/main/hal/maipai_twineyes_core.h"), (SF251, "firmware/main/hal/maipai_twineyes_core.h"), (SF252, "firmware/main/hal/maipai_twineyes_core.h")):
        text = patch.read_text()
        diff = tmp_path / (patch.stem + ".diff")
        diff.write_text(text[text.index("diff --git"):])
        run = subprocess.run(["git", "apply", f"--include={include}", str(diff)], cwd=tmp_path, capture_output=True, text=True)
        assert run.returncode == 0, run.stderr
    hal = tmp_path / "firmware" / "main" / "hal"
    src = tmp_path / "size.c"
    src.write_text('#include <stdio.h>\n#include "maipai_twineyes_core.h"\nint main(void){printf("%zu\\n", sizeof(twe_t));return 0;}\n')
    out = tmp_path / "size"
    build = subprocess.run(["cc", "-std=gnu99", f"-I{hal}", str(src), "-o", str(out), "-lm"], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-1500:]
    size = int(subprocess.run([str(out)], capture_output=True, text=True).stdout.strip())
    assert size <= PLAYER_LIMIT, f"sizeof(twe_t) is {size} B, budget {PLAYER_LIMIT} B"

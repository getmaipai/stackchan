"""The test fixture host/tests/kit_pack_fixture.py turns the playground's exported shape lists into the unit's face kit pack: a fill and an outline become two records, a state that is
null uses neutral's shapes, the coordinates become eighths of a pixel, and the unit's own parser (maipai_parts_core.h, as ORDER leaves it) accepts the result and
draws it. The real exported kit (host/tests/golden/face-kit/kit.json of the playground's branch) is checked the same way when it is in the tree."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]
needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")


def _load():
    spec = importlib.util.spec_from_file_location("kit_pack_fixture", ROOT / "host" / "tests" / "kit_pack_fixture.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KIT = {
    "parts": {
        "eyes": {
            "round": {
                "neutral": [{"k": "ellipse", "cx": 100.5, "cy": 112, "rx": 20, "ry": 20, "fill": 3, "sc": 5, "sw": 4}],
                "happy": None,
                "thinking": [{"k": "line", "x1": 80, "y1": 112, "x2": 120, "y2": 112, "w": 6, "c": 5, "op": 50}],
                "surprised": None,
                "sleepy": None,
            }
        },
        "phones": {"over": {"neutral": {"band": [{"k": "rbox", "x": 10, "y": 10, "w": 300, "h": 8, "r": 4, "fill": 13}], "cups": [{"k": "ellipse", "cx": 24, "cy": 128, "rx": 20, "ry": 24, "fill": 15}]}}},
    },
    "props": {"neutral": [{"k": "polygon", "pts": [[0, 0], [10, 0], [5, 9]], "fill": 6}], "happy": None, "thinking": None, "surprised": None, "sleepy": None},
}

C = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_parts_core.h"
int main(int argc, char** argv) {
    (void)argc;
    FILE* f = fopen(argv[1], "rb"); static uint8_t buf[70000]; size_t n = fread(buf, 1, sizeof buf, f); fclose(f);
    mpp_pack_t pk; int r = mpp_parse(buf, (uint32_t)n, &pk);
    if (r) { printf("parse error %d\n", r); return 1; }
    static uint16_t pal[MPP_COLORS]; for (int i = 0; i < MPP_COLORS; i++) pal[i] = (uint16_t)(i + 1);
    static uint16_t cv[320 * 240]; mpp_canvas_t c = {cv, 320, 320, 240}; mpp_xf_t xf; mpp_xf_default(&xf);
    mpp_part_t eye; if (!mpp_find(&pk, MPP_SH_EYES, 1, &eye)) return 2;
    printf("parts %d shapes %d poses %d\n", pk.nparts, eye.nshapes, eye.nposes);
    mpp_render_at(&eye, 0, &c, 160, 120, &xf, pal);
    printf("fill %d outline %d outside %d\n", cv[112 * 320 + 100], cv[112 * 320 + 100 - 21], cv[112 * 320 + 100 - 30]);   /* white iris, the outline ring, empty */
    mpp_part_t ph; if (!mpp_find(&pk, MPP_SH_PHONES, 1, &ph)) return 3;
    printf("phones poses %d\n", ph.nposes);
    return 0;
}
"""


@needs_cc
def test_the_kit_pack_builds_parses_and_draws(tmp_path: Path, tmp_path_factory) -> None:
    pack, ids = _load().kit_pack(KIT)
    assert ids == {"eyes": {"round": 1}, "phones": {"over": 1}, "props": {"props": 1}}
    assert pack[:4] == b"MPK2" and pack[4] == 2 and pack[5] == 3
    (tmp_path / "kit.mpk").write_bytes(pack)
    (tmp_path / "t.c").write_text(C)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(cores_dir(tmp_path_factory)), "-o", str(tmp_path / "t"), str(tmp_path / "t.c")], check=True)
    out = subprocess.run([str(tmp_path / "t"), str(tmp_path / "kit.mpk")], capture_output=True, text=True, check=True).stdout
    # the neutral eye is a fill plus an outline: two records; thinking is one record; happy, surprised and sleepy reuse neutral: five pose entries
    assert "parts 3 shapes 3 poses 5" in out
    assert "fill 4 outline 6 outside 0" in out    # color slots are stored 0 based and drawn 1 based here: slot 3 -> 4, slot 5 -> 6
    assert "phones poses 2" in out


def test_a_shape_with_a_bad_number_is_refused_with_a_plain_sentence() -> None:
    mod = _load()
    with pytest.raises(SystemExit) as e:
        mod.encode_shape({"k": "polygon", "pts": [[0, 0], [1, 1]], "fill": 1})
    assert "3 to 12" in str(e.value)
    with pytest.raises(SystemExit) as e:
        mod.encode_shape({"k": "ellipse", "cx": 9000, "cy": 0, "rx": 1, "ry": 1, "fill": 1})
    assert "outside the range" in str(e.value)
    with pytest.raises(SystemExit) as e:
        mod.encode_shape({"k": "ellipse", "cx": 1, "cy": 0, "rx": 1, "ry": 1, "fill": 1, "op": 0})
    assert "1 to 100" in str(e.value)


def test_the_real_exported_kit_fits_one_pack_when_it_is_in_the_tree() -> None:
    kit = ROOT / "host" / "tests" / "golden" / "face-kit" / "kit.json"
    if not kit.exists():
        pytest.skip("the playground's exported kit is not in this tree yet (branch ux/face-color-set, host/tests/golden/face-kit/kit.json)")
    pack, ids = _load().kit_pack(json.loads(kit.read_text()))
    assert len(pack) < 65535 and sum(len(v) for v in ids.values()) <= 255


FRAME_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_kit_core.h"
int main(int argc, char** argv) {
    (void)argc;
    FILE* f = fopen(argv[1], "rb"); static uint8_t buf[70000]; size_t n = fread(buf, 1, sizeof buf, f); fclose(f);
    mpp_pack_t pk; if (mpp_parse(buf, (uint32_t)n, &pk)) return 1;
    mk_recipe_t r; const char* why = "";
    if (mk_parse_recipe("1,0,0,0,0,0,0,0,0,0,0,0,0", "238c93,0f242d,1b6d73,fbf8f2,2d4f8f,171321,ffffff,0b2d2f,0a2729,ff8fa3,fffaf0,70b4b9,bddcdf,ffd9a0,134d51,f4efe4,9ccbce", &r, &why)) { printf("%s\n", why); return 2; }
    static uint16_t cv[MPP_FACE_W * MPP_FACE_H];
    for (int fr = 0; fr < MK_FRAMES; fr++) {
        int layers = mk_render_frame(&pk, &r, fr, cv);
        printf("frame %d layers %d bg %u band %u eye %u\n", fr, layers, cv[10 * 320 + 10] == r.pal[0], cv[230 * 320 + 10] != r.pal[0] && cv[230 * 320 + 10] != r.pal[2], cv[112 * 320 + 100] == r.pal[3]);
    }
    r.ids[MPP_SH_HAT] = 9;                                   /* a part the kit does not have */
    printf("missing %d\n", mk_render_frame(&pk, &r, 0, cv));
    return 0;
}
"""


@needs_cc
def test_the_unit_composes_all_five_frames_of_a_recipe(tmp_path: Path, tmp_path_factory) -> None:
    pack, _ = _load().kit_pack(KIT)
    (tmp_path / "kit.mpk").write_bytes(pack)
    (tmp_path / "t.c").write_text(FRAME_C)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(cores_dir(tmp_path_factory)), "-o", str(tmp_path / "t"), str(tmp_path / "t.c")], check=True)
    out = subprocess.run([str(tmp_path / "t"), str(tmp_path / "kit.mpk")], capture_output=True, text=True, check=True).stdout
    assert "frame 0 layers 2 bg 1 band 1 eye 1" in out        # the eyes and the mood marks; the backdrop and its half strength band under the face
    assert "frame 4 layers 2" in out
    assert f"missing {-(7 + 1)}" in out                       # shelf 7 (hat) is named when the kit lacks the part


FLASH_CALLS = ("maipai_assets_", "Settings", "nvs_", "esp_partition", "spi_flash", "esp_flash", "fopen", "esp_vfs", "SPIFFS")


def _kit_cc() -> str:
    """maipai_kit.cc after the kit, active-look, sync and kitface patches."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for name in (
            "SF171-face-kit-character-tools.patch",
            "SF172-kit-flash-on-main-task-boot-loop-safety.patch",
            "SF175-one-active-look.patch",
            "SF176-sync-style-push-keeps-kit.patch",
            "SF181b-kit-face-owner.patch",
            "SF181c-kit-frames-rle.patch",
        ):
            subprocess.run(["git", "-C", tmp, "apply", "--include=firmware/main/hal/maipai_kit.cc", str(ROOT / "firmware" / "patches" / name)], check=True)
        return (Path(tmp) / "firmware" / "main" / "hal" / "maipai_kit.cc").read_text()


def test_the_compose_worker_never_touches_flash() -> None:
    """The panic of SF171 (2026-11-20): ESP-IDF asserts when a task whose stack is in PSRAM starts a flash operation (cache_utils.c:134,
    esp_task_stack_is_sane_cache_disabled). The compose worker has its stack in PSRAM, so the part of maipai_kit.cc between its marker comments names no flash call:
    the kit is read and the recipe saved on the main task through Application::Schedule."""
    cc = _kit_cc()
    a = cc.index("// ---- the worker (stack in PSRAM)")
    b = cc.index("// ---- the after-boot compose")
    worker = cc[a:b]
    assert "kit_compose" in worker and "mpp_parse" in worker      # this is the worker's code
    for call in FLASH_CALLS:
        assert call not in worker.replace("save_recipe_on_main", ""), f"the worker calls {call}: flash work belongs on the main task"
    # the flash work exists, and is scheduled onto the main task
    main_part = cc[cc.index("// ---- main task only"):a]
    assert "maipai_assets_read" in main_part and "Settings" in main_part
    assert worker.count("Application::GetInstance().Schedule") >= 1


def test_the_recipe_is_saved_only_after_a_face_was_shown_and_a_failed_boot_compose_clears_the_marker() -> None:
    cc = _kit_cc()
    run = cc[cc.index("void run_job("):cc.index("void worker(")]
    assert run.index("maipai_kitface_frame_store") < run.index("save_recipe_on_main")   # saving follows successful kitface composition
    assert "MK_ALL_FRAMES" in run and "MKF_COMPOSE_ORDER" in run
    assert "pending" in cc[cc.index("void set_error"):cc.index("// ---- main task only")]       # a clean failure clears the boot-loop marker

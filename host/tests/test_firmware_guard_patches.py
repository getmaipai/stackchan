# ruff: noqa: E501
"""Screen heap in PSRAM and the fault guard (firmware patches SF292 and SF293). The rule core is plain C and its host test runs here against the patch text; the patches
are on ORDER with their header lines; the library hooks are wired the way the design says (custom malloc, assert header, guard start, screen task heartbeat)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PATCHES = HERE.parents[1] / "firmware" / "patches"
HEAP = "SF292-screen-library-heap-in-psram.patch"
GUARD = "SF293-assert-reboots-and-memory-emergency-guard.patch"


def _added(name: str, path: str) -> str:
    text = (PATCHES / name).read_text()
    block = text.split(f"+++ b/{path}\n", 1)[1].split("\n", 1)[1]
    lines = []
    for line in block.splitlines():
        if line.startswith("diff --git"):
            break
        if line.startswith("+"):
            lines.append(line[1:])
    return "\n".join(lines) + "\n"


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_the_guard_core_passes_its_tests_against_the_patch_text(tmp_path):
    (tmp_path / "maipai_guard_core.h").write_text(_added(GUARD, "firmware/main/hal/maipai_guard_core.h"))
    binary = tmp_path / "t"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{tmp_path}", str(HERE / "firmware" / "guard_core_test.c"), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and "all passed" in run.stdout, run.stdout + run.stderr


def test_the_screen_library_asks_for_psram_first_and_counts_its_bytes():
    text = _added(HEAP, "firmware/main/hal/maipai_lv_mem.c")
    assert "heap_caps_malloc_prefer(size, 2, MAIPAI_LV_PSRAM, MAIPAI_LV_INTERNAL)" in text
    assert "heap_caps_realloc_prefer(p, new_size, 2, MAIPAI_LV_PSRAM, MAIPAI_LV_INTERNAL)" in text
    for name in ("lv_malloc_core", "lv_realloc_core", "lv_free_core", "lv_mem_monitor_core", "lv_mem_test_core", "lv_mem_init", "lv_mem_deinit", "lv_mem_add_pool", "lv_mem_remove_pool"):
        assert name in text, name
    assert "+CONFIG_LV_USE_CUSTOM_MALLOC=y" in (PATCHES / HEAP).read_text()


def test_a_failed_library_check_reboots_with_a_record_and_the_screen_task_is_watched():
    text = (PATCHES / GUARD).read_text()
    assert 'target_compile_options(${MAIPAI_LVGL_LIB} PRIVATE "$<$<COMPILE_LANGUAGE:C,CXX>:-include;${CMAKE_CURRENT_LIST_DIR}/hal/maipai_lv_assert.h>")' in text
    assert "#define LV_ASSERT_HANDLER maipai_lv_assert_fail(__FILE__, __LINE__);" in text
    assert "abort();" in text and "esp_task_wdt_add(nullptr)" in text and "lv_timer_create(beat, 250" in text
    assert "maipai_guard_start();" in text and "heap_caps_register_failed_alloc_callback(on_no_memory)" in text
    assert "FATAL_ERROR" in text, "a missing library component must stop the build, not drop the handler silently"


def test_the_emergency_rule_is_the_owner_decision_and_the_patches_are_on_order_with_their_header_lines():
    core = _added(GUARD, "firmware/main/hal/maipai_guard_core.h")
    assert "#define MGD_FLOOR_BYTES 6000u" in core and "#define MGD_LOW_SECONDS 3u" in core
    assert "#define MGD_MAX_RESTARTS 2u" in core and "#define MGD_WINDOW_S 1800u" in core
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(HEAP) < order.index(GUARD) and order.index("SF291-stuck-task-reboots-the-unit.patch") < order.index(HEAP)
    for name in (HEAP, GUARD):
        text = (PATCHES / name).read_text()
        head = text.split("diff --git", 1)[0]
        for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig:"):
            assert key in head, (name, key)
        assert chr(8212) not in text, name


def test_the_network_receive_tasks_run_above_the_audio_tasks():
    text = (PATCHES / "SF296-network-receive-task-above-the-audio-tasks.patch").read_text()
    assert "kReceivePriority = 6" in text and 'xTaskGetHandle(name)' in text and '"tcp_receive", "ssl_receive"' in text
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index("SF296-network-receive-task-above-the-audio-tasks.patch") > order.index(GUARD)
    assert chr(8212) not in text

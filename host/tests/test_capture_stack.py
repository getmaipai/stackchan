"""Patch checks for the development screen capture worker stack."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "SF206-capture-off-main-stack.patch"


def _added_code():
    return "\n".join(
        line[1:]
        for line in PATCH.read_text().splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )


def _task_body_additions(code):
    start = code.index("void capture_snapshot_task(void* arg)")
    end = code.index("vTaskDeleteWithCaps(nullptr);", start)
    return code[start:end]


def test_capture_snapshot_runs_on_one_psram_stack_task():
    code = _added_code()
    creates = re.findall(r"xTaskCreate\w*WithCaps\s*\(", code)
    assert len(creates) == 1
    assert "xTaskCreatePinnedToCoreWithCaps(capture_snapshot_task, \"capture_snap\", 16384, job, 5, &task, 1, MALLOC_CAP_SPIRAM)" in code

    task = _task_body_additions(code)
    for forbidden in ("Settings", "nvs_", "esp_partition_", "esp_ota_"):
        assert forbidden not in task
    assert "LvglLockGuard" not in task


def test_only_worker_takes_snapshots_and_caller_holds_lvgl_guard():
    code = _added_code()
    task = _task_body_additions(code)
    assert "lv_snapshot_take" in task
    assert code.count("lv_snapshot_take(") == task.count("lv_snapshot_take(")

    guard = code.index("LvglLockGuard lock;")
    create = code.index("xTaskCreatePinnedToCoreWithCaps(")
    assert guard < create
    assert "xSemaphoreTake(job->done, pdMS_TO_TICKS(20000))" in code
    assert "if (timed_out)" in code


def test_caller_stack_is_logged_once_before_and_after_capture():
    code = _added_code()
    logs = re.findall(r'ESP_LOGI\(TAG, "capture caller stack bytes left (before|after) snapshot:', code)
    assert logs.count("before") == 1
    assert logs.count("after") == 1

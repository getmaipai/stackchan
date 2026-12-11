"""Patch SF200 (remote crash info): the core dump API stays on the main task and one tool is added."""

from __future__ import annotations

import re
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware" / "patches" / "SF200-remote-crash-info.patch").read_text()
API = ("esp_core_dump_image_check", "esp_core_dump_get_summary", "esp_core_dump_image_erase")


def added(text: str) -> str:
    return "\n".join(line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))


def file_part(name: str) -> str:
    parts = re.split(r"^diff --git ", PATCH, flags=re.M)
    return next(p for p in parts if p.startswith(f"a/firmware/{name} "))


def test_the_core_dump_api_is_only_in_the_function_run_on_the_main_task() -> None:
    code = added(file_part("main/hal/maipai_crash.cc"))
    start = code.index("void maipai_crash_collect()")
    end = code.index("\nconst char* maipai_crash_json()")
    for call in API:
        assert code.count(call) == code[start:end].count(call)
    assert "esp_core_dump_image_erase" not in code
    assert "esp_core_dump_get_summary" in code[start:end]


def test_no_other_added_file_calls_the_core_dump_api() -> None:
    for part in re.split(r"^diff --git ", PATCH, flags=re.M)[1:]:
        if part.startswith("a/firmware/main/hal/maipai_crash.cc "):
            continue
        assert not any(call in added(part) for call in API), part.split("\n", 1)[0]


def test_nothing_creates_a_task_with_the_crash_code_and_one_tool_is_added() -> None:
    code = added(PATCH)
    assert not re.search(r"xTaskCreate\w*WithCaps", code)
    assert "xTaskCreate" not in code
    assert code.count("AddTool(") == 1
    assert '"self.system.crash_info"' in code
    assert "maipai_crash_register_tools();" in added(file_part("main/hal/hal_mcp.cpp"))


def test_the_summary_is_collected_once_at_boot_before_the_heal_report() -> None:
    hal = added(file_part("main/hal/hal.cpp"))
    assert hal.count("maipai_crash_collect();") == 1
    assert "last_crash" in added(file_part("xiaozhi-esp32/main/protocols/websocket_protocol.cc"))


def test_the_summary_sits_in_one_static_buffer_and_nothing_is_written_to_flash() -> None:
    code = added(file_part("main/hal/maipai_crash.cc"))
    assert "char s_json[MCRASH_BUF]" in code
    assert "nvs_" not in code and "Settings" not in code

"""Patch SF44: the unit's camera frames to the household host over the avatar socket.

Each test fails on the series without SF44: the shipped image set no switch for it, the avatar worker connected to the stock server address
(empty in this build) and no frame ever reached the host (field report 2026-11-25, build 12529: every look said "a face in 0").
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "SF44-camera-frames-to-the-host-over-the-avatar-socket.patch"


def _file_block(name: str) -> str:
    text = PATCH.read_text()
    start = text.index(f"+++ b/{name}")
    return text[start:].split("\ndiff --git", 1)[0]


def _added(name: str) -> str:
    return "\n".join(line[1:] for line in _file_block(name).splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_patch_is_in_the_replay_list_and_says_where_it_runs() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert PATCH.name in order
    assert order.index(PATCH.name) > order.index("HS02-four-colored-top-icons-camera-face-mic-speaker.patch")  # it edits the camera file HS02 changed
    head = PATCH.read_text().split("diff --git", 1)[0]
    assert re.search(r"^# Placement: unit", head, re.M) and "# Check after a flash:" in head and "# Verdict: REBUILD" in head and "# Intent:" in head


def test_the_shipped_kind_turns_it_on_and_the_switch_defaults_off() -> None:
    assert "CONFIG_MAIPAI_AVATAR_TO_HOST=y" in (ROOT / "firmware" / "configs" / "sdkconfig.nofont.defaults").read_text().splitlines()
    kconfig = _added("firmware/main/Kconfig.projbuild")
    assert "config MAIPAI_AVATAR_TO_HOST" in kconfig and "default n" in kconfig  # off costs nothing, on is chosen by the kind


def test_the_socket_goes_to_the_paired_host_only_with_the_voice_credentials() -> None:
    code = _added("firmware/main/hal/hal_ws_avatar.cpp")
    assert 'Settings saved("websocket", false)' in code  # the paired host's namespace, never the cloud test route's
    assert "mav_url(voice.c_str()" in code and "maipai_tailnet_route_url(voice)" in code
    for header in ('SetHeader("Device-Id"', 'SetHeader("Client-Id"'):
        assert header in code, header
    assert 'token = "Bearer " + token' in code
    stock_use = [line for line in code.splitlines() if "secret_logic::get_server_url" in line or "generate_auth_token" in line]
    assert not stock_use  # the stock constant token and server address are never sent to the host
    assert "maipai_link_encrypted()" in code and "encrypted_link" in code  # no plain socket on the encrypted link


def test_every_frame_passes_the_privacy_gate_before_a_picture_is_taken() -> None:
    code = _added("firmware/main/hal/hal_ws_avatar.cpp")
    gate = code[code.index("void gateAndSendFrame()") :]
    gate = gate[: gate.index("bool hostEndpoint")]
    for rule in ("maipai_vision_off()", "maipai_muted()", "maipai_lock_locked()", "maipai_quiet()", "maipai_face_is_night()", "heap_caps_get_largest_free_block"):
        assert rule in gate, rule
    assert gate.index("mav_gate(") < gate.index("captureAndSendFrame()")  # refused frames take no picture
    update = code[code.index("gateAndSendFrame();") - 80 : code.index("gateAndSendFrame();") + 40]
    assert "#if CONFIG_MAIPAI_AVATAR_TO_HOST" in update


def test_frames_are_built_in_psram_and_the_camera_icon_is_not_touched() -> None:
    code = _added("firmware/main/hal/hal_ws_avatar.cpp")
    assert "MALLOC_CAP_SPIRAM" in code and "heap_caps_free(packet)" in code
    assert "monitor_cue" not in code and "maipai_banner_camera_use" not in code  # a frame for detection is not camera use (HS02)
    camera = _added("firmware/main/hal/board/stackchan_camera.cc")
    assert "CaptureFrame(false, 1)" in camera and "monitor_cue_begin" not in camera


def test_the_status_tool_is_listed_and_the_lab_may_read_it() -> None:
    tools = json.loads((ROOT / "schema" / "tools.json").read_text())
    assert tools["tools"]["self.avatar.status"] == PATCH.name
    from maipai_body.settings_page import SettingsBackend

    assert "self.avatar.status" in SettingsBackend.DEV_TOOLS
    assert 'maipai_avatar_register_tools();' in _added("firmware/main/hal/hal_mcp.cpp")


def test_the_core_test_passes_against_the_core_the_whole_series_leaves(tmp_path_factory: pytest.TempPathFactory) -> None:
    if shutil.which("cc") is None:
        pytest.skip("no C compiler on this machine")
    from firmware_order_cores import cores_dir

    include = cores_dir(tmp_path_factory)  # maipai_avatar_core.h as SF44 and SF44d leave it
    out = include.parent / "avatar_core_test"
    build = subprocess.run(
        ["cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", f"-I{include}", str(HERE / "firmware" / "avatar_core_test.c"), "-o", str(out)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(out)], capture_output=True, text=True)
    assert run.returncode == 0 and "avatar core ok" in run.stdout, run.stdout


START = PATCHES / "SF44b-start-the-avatar-service.patch"


def test_the_avatar_service_is_started_and_ticked_by_the_unit_itself() -> None:
    """Field report 2026-11-25 (build 12530): self.avatar.status said "no_address" with all counters 0 because nothing created the service."""
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(START.name) > order.index(PATCH.name)
    text = START.read_text()
    assert "maipai_avatar_start();" in text and "service = new WebSocketAvatar();" in text and "service->init();" in text
    assert "service->update();" in text  # the worker's own task ticks it: no Mooncake loop runs in this build
    assert 's_why{"not_started"}' in text
    head = text.split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head


STACKS = PATCHES / "SF44c-avatar-task-stacks-in-psram.patch"


def test_the_avatar_tasks_have_psram_stacks_below_the_touch_task_and_never_read_saved_settings() -> None:
    """SF44b put 12 KB of internal stacks on every unit; the diet's largest block (34,816) has 10 KB to spare. The stacks live in PSRAM and the tasks stay off flash."""
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(STACKS.name) > order.index(START.name)
    text = STACKS.read_text()
    added = "\n".join(line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert added.count("xTaskCreatePinnedToCoreWithCaps(") == 2 and added.count("MALLOC_CAP_SPIRAM) != pdPASS") == 2
    assert '"avatar_remote", 8192, this, 1, &_remote_task, 1,' in added and '"avatar_rx", 4096, this, 1, &task, 1,' in added  # core 1, priority 1 (touch strip task is 10)
    assert added.count("vTaskDeleteWithCaps(nullptr)") == 2
    assert "void maipai_avatar_tick()" in added and "maipai_avatar_tick();" in added  # the update task reads the saved address; the avatar task reads a copy
    host = _file_block_of(text, "firmware/main/hal/hal_ws_avatar.cpp")
    assert 'Settings saved("websocket", false)' not in "\n".join(l for l in host.splitlines() if "hostEndpoint" in l)
    removed = "\n".join(line[1:] for line in text.splitlines() if line.startswith("-") and not line.startswith("---"))
    assert 'Settings saved("websocket", false);' in removed  # hostEndpoint no longer opens saved settings
    assert "#if !CONFIG_MAIPAI_AVATAR_TO_HOST" in added and "no saved settings from this task" in added  # the device name messages keep off flash too


def _file_block_of(text: str, name: str) -> str:
    start = text.index(f"+++ b/{name}")
    return text[start:].split("\ndiff --git", 1)[0]


STARTUP = PATCHES / "SF44d-start-the-avatar-service-from-the-update-task.patch"


def test_the_service_is_started_where_code_runs_not_after_the_never_returning_app_loop() -> None:
    """Field report, build 12531: why stayed not_started because maipai_avatar_start() sat after start_xiaozhi_app(), whose run loop never returns."""
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(STARTUP.name) > order.index(STACKS.name)
    text = STARTUP.read_text()
    removed = "\n".join(line[1:] for line in text.splitlines() if line.startswith("-") and not line.startswith("---"))
    added = "\n".join(line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++"))
    assert "maipai_avatar_start();  // patch SF44" in removed  # the call after the app's loop is gone
    assert "mav_start_due(started, hal_bridge::is_xiaozhi_ready())" in added and "maipai_avatar_start();" in added
    for code in ("MAV_WHY_NO_ADDRESS", "MAV_WHY_NO_TOKEN", "MAV_WHY_TASK_FAILED", "MAV_WHY_ENCRYPTED_LINK"):
        assert code in added, code
    assert added.count("ESP_LOGW(") >= 6  # each early return and the task failure write a WARN the unit's log ring keeps

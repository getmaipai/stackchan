# ruff: noqa: E501
"""Reply stutter guards and the stuck-task reboot (firmware patches SF290 and SF291). The guards are plain text rules on the patches here: the
buffer and the pause are on by default, the gap trace is off by default (no code in a release), a full decode queue drops the oldest packet, the
pause is read by the kit compose worker and the camera, and a stuck task reboots the unit."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
GUARD = "SF290-reply-stutter-guard-buffer-pause-and-gap-trace.patch"
WDT = "SF291-stuck-task-reboots-the-unit.patch"


def _text(name: str) -> str:
    return (PATCHES / name).read_text()


def _kconfig_default(text: str, symbol: str) -> str:
    block = text.split(f"+config {symbol}\n", 1)[1]
    return next(line for line in block.splitlines() if line.startswith("+    default ")).split("default ", 1)[1]


def test_the_buffer_and_the_pause_are_on_and_the_trace_is_off_by_default():
    text = _text(GUARD)
    assert _kconfig_default(text, "MAIPAI_PLAY_BUFFER") == "y"
    assert _kconfig_default(text, "MAIPAI_REPLY_PAUSE") == "y"
    assert _kconfig_default(text, "MAIPAI_GAP_TRACE") == "n"


def test_the_pause_is_read_by_the_face_compose_worker_and_the_camera():
    text = _text(GUARD)
    assert "maipai_reply_active()) return false;" in text, "the camera skips its capture while a reply plays"
    assert "maipai_reply_active(); ++w) vTaskDelay(pdMS_TO_TICKS(50));" in text, "the compose worker naps while a reply plays"
    assert "s_reply_until_us.store(esp_timer_get_time() + 1500000);" in text, "a reply packet holds the pause for 1.5 s"


def test_a_full_decode_queue_drops_the_oldest_packet_and_the_buffer_waits_for_three_blocks():
    text = _text(GUARD)
    assert "PLAY_PREBUFFER_BLOCKS 6" in text and "MAX_PLAYBACK_TASKS_IN_QUEUE 9" in text
    assert "audio_decode_queue_.pop_front();" in text and "GapNote(\"full\")" in text


def test_the_gap_trace_names_the_tasks_and_every_trace_line_sits_behind_its_switch():
    text = _text(GUARD)
    assert 'ESP_LOGW("GAPWHO"' in text and "eTaskGetState(opus)" in text
    added = [line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    start = next(i for i, line in enumerate(added) if "who_report(int gap_ms" in line)
    window = "\n".join(added[: start + 1])
    assert "#if CONFIG_MAIPAI_GAP_TRACE" in window, "the who-ran code is inside the trace switch"
    assert "sdkconfig.gaptrace.defaults" in text


def test_a_stuck_task_reboots_the_unit_and_the_patches_are_on_order_with_their_header_lines():
    assert "+CONFIG_ESP_TASK_WDT_PANIC=y" in _text(WDT)
    assert "+CONFIG_ESP_TASK_WDT_CHECK_IDLE_TASK_CPU0=n" in _text(WDT) and "+CONFIG_ESP_TASK_WDT_CHECK_IDLE_TASK_CPU1=n" in _text(WDT), "the idle tasks must not be the judge"
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(WDT) > order.index(GUARD) > order.index("UX14c-clock-tap-on-a-closed-page-does-nothing.patch") - 1
    for name in (GUARD, WDT):
        text = _text(name)
        head = text.split("diff --git", 1)[0]
        for key in ("# Intent:", "# Placement: unit", "# Upstream:", "# Check after a flash", "# Kconfig:"):
            assert key in head, (name, key)
        assert chr(8212) not in text, name

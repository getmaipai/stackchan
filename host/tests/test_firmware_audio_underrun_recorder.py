# ruff: noqa: E501
"""Speaker stutter bisect (firmware patches SF298 and SF299). SF299 is a plain-text rule on the patch: the I2S underrun recorder counts
every unrefilled 10 ms descriptor, bins it by what the audio tasks published, drops the ring draining after a sound, prints from a low
priority task and exists only in a gap-trace image. SF298 lifts the echo-cancel fetch task above the screen task and quiets its log."""

from __future__ import annotations

from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
REC = "SF299-i2s-underrun-recorder.patch"
OUT = "SF300-audio-output-task-above-the-face-on-core-1.patch"
AFE = "SF298-audio-afe-task-above-the-screen-and-quiet-log.patch"


def _text(name: str) -> str:
    return (PATCHES / name).read_text()


def _added(name: str) -> str:
    return "\n".join(line[1:] for line in _text(name).splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_recorder_listens_to_the_send_queue_overflow_and_bins_by_what_the_tasks_published():
    text = _added(REC)
    assert "cbs.on_send_q_ovf = ur_on_ovf;" in text and "cbs.on_sent = ur_on_sent;" in text
    assert "i2s_channel_register_event_callback(tx" in text
    assert "g_ur_pq.load(std::memory_order_relaxed) > 0 ? 0 :" in text, "a decoded block waiting is the output task being late"
    assert "g_ur_dq.load(std::memory_order_relaxed) > 0 ? 1 : 2" in text, "packets waiting is the decoder; nothing is the supply"


def test_the_callbacks_register_before_the_channel_is_enabled_and_the_interrupt_uses_no_lock():
    text = _added(REC)
    assert "ur_start(tx_handle_);  // patch SF299: callbacks are registered before the channel is enabled" in text
    assert "ESP_ERROR_CHECK(i2s_channel_enable(tx_handle_));" in _text(REC), "the enable line is the context of the hunk, so the call sits right above it"
    assert "IRAM_ATTR bool ur_on_ovf" in text and "IRAM_ATTR bool ur_on_sent" in text
    assert "atomic<int64_t>" not in text, "a 64 bit atomic may take a lock; the interrupt must not"


def test_the_ring_draining_after_a_sound_is_dropped_and_the_line_prints_off_the_audio_task():
    text = _added(REC)
    assert "ur_note_write_start" in text and "g_ur_tail[bin]" in text and "for (auto& t : g_ur_tail) t.store(0);" in text
    assert 'xTaskCreate(ur_report_task, "ur_report", 5120, nullptr, 1, nullptr);' in text
    assert 'ESP_LOGW("UNDERRUN"' in text and "max_return_gap" in text


def test_the_recorder_exists_only_in_a_gap_trace_image_and_sits_on_order():
    text = _text(REC)
    assert "#if CONFIG_MAIPAI_GAP_TRACE" in text and "# Kconfig: none (uses MAIPAI_GAP_TRACE from SF290)" in text
    assert text.count("MAIPAI_UR_PUB();  // patch SF299") == 5, "the queue sizes are published at the five places the queues change"
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(REC) > order.index(AFE) > order.index("SF290-reply-stutter-guard-buffer-pause-and-gap-trace.patch")
    for line in ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:"):
        assert line in text and line in _text(AFE)


def test_the_echo_cancel_fetch_task_sits_above_the_screen_task_and_its_log_is_errors_only():
    text = _added(AFE)
    assert 'esp_log_level_set("AFE", ESP_LOG_ERROR);' in text
    assert '"audio_afe", kProcessingTaskStackSize, this, 5,' in text


def test_the_output_task_runs_at_priority_9_pinned_to_core_1_after_the_recorder():
    text = _added(OUT)
    assert "xTaskCreatePinnedToCore(" in text and '"audio_output", 2048, this, 9, &audio_output_task_handle_, 1);' in text or '"audio_output", 2048 * 2, this, 9, &audio_output_task_handle_, 1);' in text
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(OUT) == order.index(REC) + 1
    for line in ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:"):
        assert line in _text(OUT)


OPUS = "SF301-opus-task-priority-8.patch"


def test_the_opus_task_runs_at_priority_8_in_both_create_paths_and_sits_on_order():
    text = _added(OPUS)
    assert "kOpusStack, this, 8, s_opus_stack, s_opus_tcb);" in text and "2048 * 12, this, 8, &opus_codec_task_handle_);" in text
    assert "this, 5," not in text
    order = (PATCHES / "ORDER").read_text().split()
    assert order.index(AFE) < order.index(REC) < order.index(OUT) < order.index(OPUS)

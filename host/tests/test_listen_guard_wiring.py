"""The unit's listen path uses the LG01 rules (patch LG02): turn ids on every listen message, the no_audio watch, and its end."""

from __future__ import annotations

from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware" / "patches" / "LG02-listen-guard-wiring.patch").read_text()


def test_order_lists_the_patch_after_lg01() -> None:
    order = (Path(__file__).resolve().parents[2] / "firmware" / "patches" / "ORDER").read_text().split()
    assert order.index("LG02-listen-guard-wiring.patch") > order.index("LG01-listen-end-core.patch")


def test_start_and_detect_carry_a_turn_id() -> None:
    assert '\\"state\\":\\"start\\",\\"turn_id\\":" + std::to_string(maipai_listen_open(false))' in PATCH
    assert '\\"state\\":\\"detect\\",\\"turn_id\\":' in PATCH
    assert "maipai_listen_open(true)" in PATCH


def test_a_start_after_a_detect_keeps_the_number() -> None:
    assert "if (!detect && s_detect_open)" in PATCH


def test_first_sent_frame_ends_the_watch_and_leaving_listening_closes_it() -> None:
    assert "if (lg02_sent) maipai_listen_frame_sent();" in PATCH
    assert "if (new_state != kDeviceStateListening) {\n+        maipai_listen_close();" in PATCH


def test_no_audio_event_and_return_to_idle() -> None:
    assert 'device_events_push("listen_ended", extra);' in PATCH
    assert '\\"why\\":\\"no_audio\\"' in PATCH
    assert "app.SetDeviceState(kDeviceStateIdle)" in PATCH

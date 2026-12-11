"""Patch HS02: four colored top-row icons (camera, face, microphone, speaker), the stuck red microphone and the camera glyph that lit at random.

Each test fails on the series without HS02: the red microphone glyph is drawn by UI04 and raised at the wake word, and the face-finding looks call the camera cue.
"""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATCHES = ROOT / "firmware" / "patches"
PATCH = PATCHES / "HS02-four-colored-top-icons-camera-face-mic-speaker.patch"


def _lines(sign: str) -> str:
    skip = "+++" if sign == "+" else "---"
    return "\n".join(line[1:] for line in PATCH.read_text().splitlines() if line.startswith(sign) and not line.startswith(skip))


def test_the_patch_follows_hs01_in_the_replay_list_and_says_where_it_runs() -> None:
    order = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    assert order.index(PATCH.name) == order.index("HS01-hearing-and-speaking-icons-in-the-status-row.patch") + 1
    head = PATCH.read_text().split("diff --git", 1)[0]
    assert "# Placement: unit" in head and "# Check after a flash:" in head and "# Intent:" in head


def test_there_is_one_microphone_indicator_the_red_glyph_is_gone() -> None:
    removed, added = _lines("-"), _lines("+")
    assert "case MB_FLAG_MIC" in removed and "255, 90, 80" in removed  # the red capsule UI04 drew is deleted
    assert "mb_flag(s_b, MB_FLAG_MIC" in removed and "mb_flag(s_b, MB_FLAG_MIC" not in added  # and nothing raises the flag again
    assert "mhs_hear(&in)" in added and "MHS_ICON_HEAR" in added  # the hearing icon, recomputed from the device state every tick, is the only microphone


def test_a_face_finding_look_is_not_camera_use() -> None:
    text = PATCH.read_text()
    seek = text[text.index("+++ b/firmware/main/hal/maipai_seek.cc") :].split("diff --git", 1)[0]
    assert "-void op_cue(void*, uint32_t ms) { hal_bridge::monitor_cue_begin" in seek and "+void op_cue(void*, uint32_t) {}" in seek
    facedet = text[text.index("+++ b/firmware/main/hal/maipai_facedet.cc") :].split("diff --git", 1)[0]
    assert "-    hal_bridge::monitor_cue_begin(static_cast<int>(kCueMs));" in facedet
    camera = text[text.index("+++ b/firmware/main/hal/board/stackchan_camera.cc") :].split("diff --git", 1)[0]
    assert "+    if (maipai_remote_active()) hal_bridge::monitor_cue_begin(MC_HOLD_STREAM_MS);" in camera  # the host's own looks over the stream do not count
    assert "Capture()" not in camera or "MC_HOLD_PHOTO_MS" not in "\n".join(line for line in camera.splitlines() if line.startswith("-"))  # the photo cue stays


def test_the_camera_cue_raises_the_camera_icon_state_not_a_glyph_flag() -> None:
    text = PATCH.read_text()
    display = text[text.index("+++ b/firmware/main/hal/board/stackchan_display.cc") :].split("diff --git", 1)[0]
    assert "+    maipai_banner_camera_use();" in display and "-    maipai_banner_flag(MB_FLAG_CAMERA, true" in display


def test_the_four_icons_use_one_palette_and_no_red() -> None:
    added = _lines("+")
    assert "mhs_color" in added and "MHS_COLOR_IDLE 0xFFFFFFu" in added
    assert "255, 90, 80" not in added  # red is for security alerts
    for forbidden in ("heap_caps", "malloc", "lv_canvas", "lv_draw_buf", "lv_image", "new (", "std::vector"):
        assert forbidden not in added, forbidden


def test_vision_off_and_quiet_cross_out_camera_and_face_and_the_hold_is_about_a_second() -> None:
    added = _lines("+")
    assert "in->vision_off = (bits & kPrivVision) != 0;" in added
    assert "define MHS_FACE_HOLD_MS 1200u" in added and "define MHS_CAM_HOLD_MS 1200u" in added


def test_the_connection_dot_follows_link_and_engines_with_hysteresis_and_is_not_over_the_text() -> None:
    added = _lines("+")
    assert "mhs_dot_step(&s_dot_logic, mhs_dot_raw(s_link_look, s_health_bits), now)" in added
    assert "define MHS_DOT_BAD_MS 3000u" in added and "define MHS_DOT_GOOD_MS 5000u" in added
    assert "st->link_look = s_banner_link;" in added  # the unit's own link look, not a host round trip
    assert "box(lv_layer_top(), 6, MB_ROW_Y + (MB_ROW_H - 6) / 2, 6, 6, LV_RADIUS_CIRCLE)" in added  # x 6 to 12 keeps the 4 px edge margin; the message text starts at x 12
    assert "0xFF4D4Du" in added  # the one red outside security alerts, the owner's choice for "down"


def test_wifi_state_owns_the_upper_left_and_the_ring_reads_the_route_in_use() -> None:
    added = _lines("+")
    assert "mhs_net_step(&s_net_logic, s_wifi_up, now)" in added  # the unit's own Wi-Fi state (the polled station info), no host round trip
    assert "define MHS_NET_GIVEUP_MS 10000u" in added
    assert "mb_flag(s_b, MB_FLAG_WIFI, 0, now, 0);" in added  # the strip's Wi-Fi glyph moved to the corner
    assert "s_url_private.store(mhs_url_is_tailnet(url.c_str()));" in added  # every hub connect passes maipai_tailnet_route_url
    assert "in->tailnet = maipai_tailnet_url_private();" in added


def test_every_icon_is_set_by_its_event_not_a_scan() -> None:
    added = _lines("+")
    assert "maipai_banner_hs_event(MHS_EV_WAKE);" in added  # the wake-word hit (maipai_listen_wake) switches the microphone at once
    assert "listening_now ? MHS_EV_WAKE : MHS_EV_LISTEN_END" in added and "MHS_EV_SPEAK_START : MHS_EV_SPEAK_END" in added
    assert "mhs_ev_merge(&s_ev, &in, now);" in added
    assert "lv_timer_ready(s_timer);" in added  # an event wakes the banner's timer instead of waiting for its step
    assert "maipai_banner_link_event(look);" in added and "WIFI_EVENT_STA_DISCONNECTED" in added and "IP_EVENT_STA_GOT_IP" in added
    assert "define MHS_WAKE_HOLD_MS 3000u" in added  # the wake mark lets go by itself: the old red microphone could stay

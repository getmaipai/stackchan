"""The check-in carries only what Home reads. Home's check-in route (PUT /me/checkin) parses a fixed list of fields and discards the rest, so
a key outside that list is dead weight on the wire. Fifteen were removed; this pins the payload to the keys that remain. `crash_resets` and `free_heap_min` stay until the spec carries them as
health fields: nothing shows a crash loop or a low memory mark today, so they are the only record of it."""

from __future__ import annotations

from maipai_body.link.checkin import build_payload

ALWAYS = {
    "online", "last_seen", "ip", "firmware_version", "bot_version", "signal", "boot_reason", "self_restarts", "heal_hold",
    "mic_level", "battery_level", "charging", "timers_active", "updating", "muted", "link_encrypted", "link_path",
    "link_state", "link_attempt", "crash_resets", "free_heap_min",
}  # fmt: skip
REMOVED = {
    "device_id", "board", "rssi", "free_heap_internal", "psram_free", "update_progress", "quiet",
    "mic_off_verified", "mute_source", "wifi_current", "wifi_saved_at", "wifi_last", "connected_since", "orientation", "vision_off",
}  # fmt: skip


def _payload(**extra):
    return build_payload(
        device_id="x", address="192.0.2.5", facts={"fw_rssi": -50, "int_free": 1, "boot_crash_resets": 2, "muted": 1, "mic_off_verified": 1},
        status={"network": {"ssid": "Home", "signal": "strong"}}, bot_version="1", now=10.0, **extra,
    )  # fmt: skip


def test_the_payload_holds_exactly_the_keys_home_reads() -> None:
    assert set(_payload()) == ALWAYS


def test_the_conditional_keys_are_the_mood_and_the_saved_networks_only() -> None:
    payload = _payload(wifi_saved=["Home"], mood={"level": "ok", "reason": "x"})
    assert set(payload) == ALWAYS | {"wifi_saved", "mood"}
    assert not set(payload) & REMOVED

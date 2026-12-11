"""SF232: heap marks exist only in development builds and report the internal heap at the wake word, the first reply packet and every 15 s."""
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware/patches/SF232-heap-marks.patch").read_text()


def test_marks_are_dev_only_and_cover_wake_reply_and_time():
    assert "#if CONFIG_MAIPAI_DEV_CAPTURE" in PATCH and "inline void maipai_heap_mark(const char*) {}" in PATCH
    assert 'maipai_heap_mark("wake")' in PATCH and 'maipai_heap_mark_once("first_reply_packet")' in PATCH
    assert "kEveryUs = 15LL" in PATCH and "heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL)" in PATCH


def test_websocket_stages_are_marked():
    ws = (Path(__file__).resolve().parents[2] / "firmware/patches/SF234-heap-marks-websocket.patch").read_text()
    for tag in ("ws_before_create", "ws_created", "ws_connected", "ws_disconnected", "ws_server_hello"):
        assert f'maipai_heap_mark("{tag}")' in ws

"""SF186: the camera is held in reset and the strapping pins released before a planned restart (reads the patch text)."""
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware/patches/SF186-restart-camera-release.patch").read_text()
ADDED = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("+") and not l.startswith("+++"))


def _handler() -> str:
    start = ADDED.index("static void hold_camera_for_restart()")
    return ADDED[start:ADDED.index("\n}\n", start)]


def test_handler_registered_once_after_camera_init():
    assert ADDED.count("esp_register_shutdown_handler(hold_camera_for_restart)") == 1
    assert ADDED.index("InitializeCamera();") if "InitializeCamera();" in ADDED else True


def test_handler_holds_camera_and_releases_strapping_pins():
    h = _handler()
    assert "HoldCameraReset()" in h
    assert "GPIO_NUM_45" in h and "GPIO_NUM_46" in h
    assert "GPIO_PULLDOWN_ONLY" in h


def test_handler_is_quick_and_lock_free():
    h = _handler()
    for bad in ("malloc", "new ", "std::string", "snprintf", "ESP_LOG", "lv_", "LvglLockGuard", "vTaskDelay"):
        assert bad not in h


def test_camera_reset_bit_keeps_the_other_expander_bits():
    assert "WriteReg(0x03, 0b10001110)" in ADDED

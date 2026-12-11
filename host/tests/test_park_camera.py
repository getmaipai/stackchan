"""SF207 parks the camera through the existing reset hold, behind the dev capture gate."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = (ROOT / "firmware/patches/SF207-park-camera-tool.patch").read_text()
SF186 = (ROOT / "firmware/patches/SF186-restart-camera-release.patch").read_text()
ADDED = "\n".join(line[1:] for line in PATCH.splitlines() if line.startswith("+") and not line.startswith("+++"))
SF186_ADDED = "\n".join(line[1:] for line in SF186.splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_tool_is_dev_only_and_uses_the_capture_remote_gate():
    assert "#if CONFIG_MAIPAI_DEV_CAPTURE" in ADDED
    assert 'AddTool("self.system.park_camera"' in ADDED
    assert 'maipai_remote_gate("capture"' in ADDED
    assert "Property(\"source\"" in ADDED
    assert "Property(\"token\"" in ADDED
    assert "hal_bridge::park_camera(&gpio45, &gpio46)" in ADDED


def test_shutdown_and_tool_share_the_camera_hold():
    assert "esp_register_shutdown_handler(hold_camera_for_restart)" in SF186_ADDED
    assert "static void hold_camera_for_restart()" in SF186_ADDED
    assert "hold_camera_for_restart();" in ADDED
    assert SF186_ADDED.count("WriteReg(0x03, 0b10001110)") == 1
    assert ADDED.count("WriteReg(0x03, 0b10001110)") == 1


def test_success_answer_has_park_state_and_live_gpio_levels():
    assert '"parked\\":true' in ADDED
    assert '"gpio45\\":' in ADDED
    assert '"gpio46\\":' in ADDED
    assert "gpio_get_level(GPIO_NUM_45)" in ADDED
    assert "gpio_get_level(GPIO_NUM_46)" in ADDED

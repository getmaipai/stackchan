"""Patch checks for the kit pose diagnostics and blink capture."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
SF183 = (PATCHES / "SF183-kit-pose-status-and-pose-tool.patch").read_text()
SF184 = (PATCHES / "SF184-capture-on-blink.patch").read_text()
SF185 = (PATCHES / "SF185-kit-blink-diagnostics.patch").read_text()


def additions(patch):
    return "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_status_and_pose_tool_are_development_gated():
    code = additions(SF183)
    assert '\\"pose\\":\\"%s\\"' in code and '\\"blinks\\":%u' in code
    assert "#if CONFIG_MAIPAI_DEV_CAPTURE" in code
    assert code.index("#if CONFIG_MAIPAI_DEV_CAPTURE") < code.index('mcp.AddTool("self.character.pose"') < code.index("#endif")
    assert 'maipai_remote_gate("capture"' in code
    assert "hold_ms < 1 || hold_ms > 60000" in code


def test_capture_can_wait_for_blink_outside_lvgl_lock():
    code = additions(SF184) + "\n" + additions(SF185)
    assert 'Property("on_blink", kPropertyTypeBoolean, false)' in code
    assert 'Property("timeout_ms", kPropertyTypeInteger, 6000, 100, 20000)' in code
    poll = code.index("while (maipai_kitface_shown_frame()")
    snapshot_lock = code.index("LvglLockGuard lock;")
    assert poll < snapshot_lock
    assert "vTaskDelay(pdMS_TO_TICKS(5))" in code
    assert "No blink came within %d ms (the face is showing %s, blink reason %s)." in code


def test_blink_diagnostics_cover_status_and_scheduler_hold():
    code = additions(SF185)
    for field in ('\\"want\\":\\"%s\\"', '\\"emotion\\":%d', '\\"blinks_due\\":%u', '\\"blink_why\\":\\"%s\\"', '\\"held_ms\\":%u'):
        assert field in code
    assert "mkf_blink_closed(&s_blink, now)" in code
    assert "const bool blink_closed = mkf_blink_closed(&s_blink, now);" in code
    assert not re.search(r"if\s*\(\s*!force_active[^)]*\)\s*[^;]*mkf_blink_closed", code)


def test_status_reports_the_kit_version_limits_and_the_reader_refuses_newer_kits():
    """SF199: the host reads kit_max_version and pose_max before it installs a kit."""
    sf199 = (Path(__file__).resolve().parents[2] / "firmware/patches/SF199-kit-version-gate.patch").read_text()
    added = "\n".join(l[1:] for l in sf199.splitlines() if l.startswith("+") and not l.startswith("+++"))
    assert '\\"kit_version\\":%u,\\"kit_max_version\\":%u,\\"pose_max\\":%u' in added
    assert "MPP_KIT_MAX_VERSION" in added and "if (pack[6] > MPP_KIT_MAX_VERSION) return MPP_E_VERSION;" in added

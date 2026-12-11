"""The capture tool must never be in a release image."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
PATCH = (ROOT / "firmware/patches/SF177-dev-screen-capture.patch").read_text()


def test_capture_is_only_in_the_development_overlay():
    overlays = [ROOT / "firmware/sdkconfig.nofont.defaults", *sorted((ROOT / "firmware/configs").glob("*"))]
    for overlay in overlays:
        if overlay.is_file():
            assert "MAIPAI_DEV_CAPTURE" not in overlay.read_text(), overlay
    kconfig = re.search(r"config MAIPAI_DEV_CAPTURE(.*?)(?=\nconfig |\Z)", PATCH, re.S)
    assert kconfig and re.search(r"default n", kconfig.group(1))
    assert "CONFIG_MAIPAI_DEV_CAPTURE=y" in PATCH
    code = PATCH.split("+++ b/firmware/main/hal/maipai_capture.cc", 1)[1]
    assert "#if CONFIG_MAIPAI_DEV_CAPTURE" in code
    assert "maipai_privacy_bits() != 0" in code
    assert 'maipai_remote_gate("capture"' in code
    assert "sdkconfig.devcapture.defaults" in PATCH

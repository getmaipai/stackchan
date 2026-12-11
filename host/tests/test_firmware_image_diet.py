"""The image diet (patches DT01 and DT02, 2026-11-25) keeps what the firmware needs and leaves out what it must not carry.

A cut that breaks the link or a shipped behavior is found here before a build: the private-network client calls mbedtls_strerror,
the diagnostics print the error names, the screens create no calendar or table, and the C++ stream classes stay out.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOFONT = (ROOT / "firmware/configs/sdkconfig.nofont.defaults").read_text()
PATCH = (ROOT / "firmware/patches/DT01-keep-c-streams-and-locale-out-of-the-image.patch").read_text()
ORDER = (ROOT / "firmware/patches/ORDER").read_text().split()


def _active(line: str) -> bool:
    return any(x.strip() == line for x in NOFONT.splitlines())


def test_the_diet_overlay_has_its_cuts():
    assert _active("CONFIG_COMPILER_OPTIMIZATION_ASSERTIONS_SILENT=y")
    for widget in ("CALENDAR", "ROLLER", "TABLE", "TEXTAREA", "DROPDOWN", "SPINNER", "SCALE", "BUTTONMATRIX", "CHECKBOX", "SWITCH", "ARCLABEL", "IMAGEBUTTON"):
        assert _active(f"# CONFIG_LV_USE_{widget} is not set"), widget
    assert _active("# CONFIG_LOG_IN_IRAM is not set")


def test_the_diet_keeps_what_the_firmware_uses():
    # mbedtls_strerror is called by the private-network client: without the error strings the image does not link.
    assert "CONFIG_MBEDTLS_ERROR_STRINGS" not in NOFONT
    # the diagnostics print esp_err_to_name; the setup screen draws the waveform chart; the QR code needs the canvas.
    for kept in ("ESP_ERR_TO_NAME_LOOKUP", "LV_USE_CHART", "LV_USE_CANVAS", "LV_USE_QRCODE", "LV_USE_SLIDER", "LV_USE_BAR", "LV_USE_ARC=", "AEC"):
        assert kept not in NOFONT, kept


def test_fd01_is_replayed_and_keeps_the_stream_classes_out():
    assert "DT01-keep-c-streams-and-locale-out-of-the-image.patch" in ORDER
    assert PATCH.count("# Placement:") == 1
    assert '-#include <sstream>' in PATCH
    assert "FMT_STATIC_THOUSANDS_SEPARATOR" in PATCH and "ARDUINOJSON_ENABLE_STD_STREAM=0" in PATCH
    # the wake word list still splits on ';' and skips empty parts; the avatar match still splits on white space
    assert "strchr(begin, ';')" in PATCH and "if (end > begin)" in PATCH
    assert "isspace" in PATCH

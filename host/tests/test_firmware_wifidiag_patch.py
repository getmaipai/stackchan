# ruff: noqa: E501
"""The Wi-Fi join failure screen (patch WD01): it is on ORDER after the roaming patches with its header lines, the plain-C
core compiles and passes against the header as the whole ORDER leaves it, the vendor edit and the optional switch are in
place, and the patch carries no em dash or key."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

HERE = Path(__file__).resolve().parent
PATCHES = HERE.parents[1] / "firmware" / "patches"
NAME = "WD01-wifi-join-failure-screen.patch"


def _order() -> list[str]:
    return [n.strip() for n in (PATCHES / "ORDER").read_text().splitlines() if n.strip() and not n.startswith("#")]


def test_listed_after_the_roaming_patches_and_documented():
    order = _order()
    assert order.count(NAME) == 1
    assert order.index(NAME) > order.index("RM02-wifi-roam-move-to-stronger-ap.patch")
    head = (PATCHES / NAME).read_text().split("diff --git", 1)[0]
    for key in ("# Intent:", "# Placement:", "# Upstream:", "# Check after a flash:", "# Kconfig:"):
        assert key in head, key


def test_optional_and_cheap_when_off_and_no_dash_or_key():
    text = (PATCHES / NAME).read_text()
    assert "config MAIPAI_WIFIDIAG" in text and "default y" in text
    assert "#if CONFIG_MAIPAI_WIFIDIAG" in text and "static inline void maipai_wifidiag_scan" in text  # off: empty inlines
    assert "message(FATAL_ERROR \"MaiPai WD01" in text  # a vendor update cannot silently drop the hooks
    ours = [line for line in text.splitlines() if line.startswith(("+", "#"))]
    assert not any(chr(0x2014) in line for line in ours)
    assert re.search(r"tskey-[A-Za-z0-9_]{8,}", text) is None
    # the event task only copies: nothing in the scan handler draws or builds lines
    assert "hal_bridge::show_text_cover(v.line[0], v.line[1]" in text and "maipai_wifidiag_interval" in text and "esp_timer_start_once(s_timer" in text


@pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
def test_the_core_test_passes_against_the_core_the_whole_order_leaves(tmp_path, tmp_path_factory):
    hal = cores_dir(tmp_path_factory)
    binary = tmp_path / "t"
    build = subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{hal}", str(HERE / "firmware" / "wifidiag_core_test.c"), "-o", str(binary)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and "PASS" in run.stdout, run.stdout + run.stderr

"""The setup page as the whole of ``firmware/patches/ORDER`` leaves it (patch SF145): Wi-Fi name and password only, six languages.

The older test_portal_core.py checks the first portal patches; this one checks what the unit serves now."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")

TABLE = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_portal_core.h"
int main(int argc, char** argv) { char b[2048]; (void)argc; mp_table_json(atoi(argv[1]), b, sizeof(b)); puts(b); return 0; }
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    hal = cores_dir(tmp_path_factory)
    text = (hal.parent.parent / "portal" / "maipai_portal_page.h").read_text()
    return re.search(r'R"MPHTML\((.*)\)MPHTML"', text, re.S).group(1)


def test_page_has_only_the_wifi_fields(page):
    ids = set(re.findall(r"\bid=(\w+)", page))
    assert {"n", "p", "b", "m", "l", "s"} <= ids
    for gone in ("c", "h", "k", "q", "d"):
        assert gone not in ids, f"field {gone} should be gone"
    for word in ("host", "tkey", "tpeer", "finish", "code"):
        assert word not in page


def test_page_uses_only_known_slots(page):
    used = {int(n) for n in re.findall(r"data-t=(\d+)", page)} | {int(n) for n in re.findall(r"T\[(\d+)\]", page)}
    used |= {int(n) for n in re.findall(r"say\((\d+)", page)} | {int(n) for n in re.findall(r"\?(\d+):", page)}
    assert max(used) < 17
    assert page.count("@T@") == 1


@needs_cc
def test_six_languages_fit_the_page_budget(page, tmp_path, tmp_path_factory):
    src = tmp_path / "t.c"
    src.write_text(TABLE)
    exe = tmp_path / "t"
    build = subprocess.run(["cc", "-std=gnu99", f"-I{cores_dir(tmp_path_factory)}", str(src), "-o", str(exe)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-1000:]
    for lang in range(6):
        table = subprocess.run([str(exe), str(lang)], capture_output=True, text=True).stdout.strip()
        body = page.replace("@T@", table).encode()
        assert 1500 < len(body) < 7000, f"language {lang} page is {len(body)} bytes"

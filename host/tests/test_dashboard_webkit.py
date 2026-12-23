"""The dashboard is an app shell: the page never scrolls, the nav stays put, only the main pane scrolls.

Two layers. The CSS rule tests always run. The WebKit proof (Playwright's WebKit is the Safari engine) runs when a Python with Playwright and its WebKit
build exists: `.runs/webkit-venv` (made with: uv venv .runs/webkit-venv; uv pip install --python .runs/webkit-venv/bin/python playwright;
.runs/webkit-venv/bin/python -m playwright install webkit) or the path in MAIPAI_WEBKIT_PYTHON. Without it that one test skips and says how to get it."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from maipai_bot_host import shell_style

ROOT = Path(__file__).resolve().parents[2]
CSS = Path(shell_style.__file__).read_text(encoding="utf-8")  # the shared module in the pinned bot-host package


def rule(selector: str) -> str:
    found = re.search(r"(?m)^" + re.escape(selector) + r"\{([^}]*)\}", CSS)
    assert found, f"no rule for {selector}"
    return found.group(1)


def test_the_body_is_one_window_tall_and_never_scrolls():
    body = rule("body.a2")
    assert "overflow:hidden" in body and "height:100vh" in body and "height:100dvh" in body


def test_the_shell_is_a_grid_with_a_fixed_nav_column_and_the_main_pane():
    app = rule(".a2 .app")
    assert "display:grid" in app and "grid-template-columns:232px minmax(0,1fr)" in app
    assert "height:100vh" in app and "height:100dvh" in app and "overflow:hidden" in app


def test_the_nav_scrolls_alone_and_the_main_pane_is_the_only_scroll_container():
    side = rule(".side")
    assert "overflow-y:auto" in side and "overscroll-behavior:contain" in side and "height:100%" in side and "min-height:0" in side
    pane = rule(".a2 .pane")
    assert "overflow-y:auto" in pane and "-webkit-overflow-scrolling:touch" in pane and "overscroll-behavior:contain" in pane and "height:100%" in pane and "min-height:0" in pane


def test_the_phone_keeps_the_bottom_bar_fixed_and_scrolls_the_pane_above_it():
    phone = CSS[CSS.index("@media (max-width:760px){"):]
    assert ".a2 .app{display:block;" in phone or ".a2 .app{display:block}" in phone
    assert "height:100dvh" in phone or "height:100%" in phone
    assert "position:fixed" in rule(".bottom")


def test_the_main_pane_takes_the_keyboard_without_a_click():
    from maipai_bot_host.settings_ui import shell as engine  # the shell script is the framework's

    shell = engine.JS
    assert "tabindex:-1" in shell and ".focus({preventScroll:true})" in shell.replace(" ", "")
    assert "window.scrollTo" not in shell, "the page no longer scrolls: scroll the main pane instead"


def _webkit_python() -> Path | None:
    for candidate in (os.environ.get("MAIPAI_WEBKIT_PYTHON"), str(ROOT / ".runs" / "webkit-venv" / "bin" / "python")):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


def test_webkit_proves_the_shell_does_not_move(tmp_path):
    python = _webkit_python()
    if python is None:
        pytest.skip("no WebKit: make .runs/webkit-venv (see this file's docstring) or set MAIPAI_WEBKIT_PYTHON")
    import socket
    import sys
    import time
    import urllib.request

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "maipai_body.settings_sim", "--port", str(port), "--data", str(tmp_path), "--wizard-demo"], cwd=ROOT / "host",
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/settings", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        done = subprocess.run([str(python), str(ROOT / "scripts" / "webkit-shell-check.py"), "--url", f"http://127.0.0.1:{port}"], capture_output=True, text=True, cwd=ROOT, timeout=240)
    finally:
        server.terminate()
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, done.stdout + done.stderr
    failed = [line for line in lines if not line["ok"]]
    assert not failed and done.returncode == 0, json.dumps(failed, indent=1) + done.stderr[-500:]

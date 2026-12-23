"""With no robot added, the left menu locks everything but Home (owner decision 2026-11-19, widened the same day); search and the
language dropdown stay open, and everything unlocks the moment a robot is added. Rule tests on the page code, plus a WebKit run against the
empty lab (settings_sim --empty) and a one-robot host when .runs/webkit-venv exists (see test_dashboard_webkit.py). Placement: host-side test."""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from maipai_body import settings_ui_table as settings_ui_shell
from tests.test_dashboard_webkit import _webkit_python

ROOT = Path(__file__).resolve().parents[2]
JS = settings_ui_shell.JS


def test_the_menu_locks_everything_but_home():
    assert "const LOCKNAV=new Set(['personalize','ai','network','control','system'])" in JS
    assert "function navLocked(id){return LOCKNAV.has(id)&&!UNITS.length}" in JS


def test_a_locked_item_is_disabled_for_screen_readers_and_the_keyboard_with_a_lock_and_a_line():
    assert "aria-disabled','true'" in JS and "a.tabIndex=-1" in JS and "Plug in your first robot first." in JS and "nlk" in JS


def test_clicking_a_locked_item_says_why_and_does_not_navigate():
    assert "if(HOOKS.locked(n[0],'')){toast(HOOKS.lockText());return}" in JS and JS.count("onclick:navClick(n)") == 2  # the side nav and the phone bar
    assert "lockText:()=>T('Plug in your first robot to unlock this')" in JS


def test_reaching_a_locked_page_by_address_goes_home_with_a_line():
    assert "locked:(page,detail)=>LOCKNAV.has(page)&&!UNITS.length&&!(page==='network'&&detail==='pair')" in JS
    assert "if(HOOKS.locked(page,detail)){toast(HOOKS.lockText());location.replace(SECT+HOME);return}" in JS


def test_search_shows_locked_items_with_the_reason_and_the_fix():
    assert "HOOKS.locked(e.page,'')?lockedRow(HOOKS.lockOf(e))" in JS and "lockOf:e=>lockFor('robot',()=>nav(HOME,''),{label:e.label})" in JS
    from maipai_bot_host.settings_ui import wizard as settings_ui_wizard

    assert "robot:['Plug in your first robot first.','Plug in a robot']" in settings_ui_wizard.JS


def test_the_menu_unlocks_live_when_a_robot_is_added():
    from maipai_body import settings_ui_p_addrobot

    assert "applyLocks()" in settings_ui_p_addrobot.JS.split("async function loadUnits")[1].split("\n")[0]


def _serve(tmp_path, *flags):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "maipai_body.settings_sim", "--port", str(port), "--data", str(tmp_path), *flags], cwd=ROOT / "host",
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/settings", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    return server, port


@pytest.mark.parametrize("expect,flags", [("locked", ["--empty", "--usb-demo", "none"]), ("open", [])])
def test_webkit_proves_the_lock(tmp_path, expect, flags):
    python = _webkit_python()
    if python is None:
        pytest.skip("no WebKit: make .runs/webkit-venv (see test_dashboard_webkit.py) or set MAIPAI_WEBKIT_PYTHON")
    server, port = _serve(tmp_path, *flags)
    try:
        done = subprocess.run([str(python), str(ROOT / "scripts" / "webkit-lock-check.py"), "--url", f"http://127.0.0.1:{port}", "--expect", expect],
                              capture_output=True, text=True, cwd=ROOT, timeout=240)
    finally:
        server.terminate()
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, done.stdout + done.stderr
    failed = [line for line in lines if not line["ok"]]
    assert not failed and done.returncode == 0, json.dumps(failed, indent=1) + done.stderr[-500:]

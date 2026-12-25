"""The host program starts without the other robot's SDK, and its base dependencies never name it."""

import os
import subprocess
import sys
from pathlib import Path

HOST = Path(__file__).resolve().parents[1]


def test_the_hosted_stackchan_host_imports_without_the_other_robots_sdk():
    code = (
        "import sys, importlib.abc\n"
        "class Block(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.startswith(('maipai_body.bodies.reachy_mini', 'maipai_body.moves', 'reachy_mini')):\n"
        "            raise ImportError('blocked in a StackChan release: ' + name)\n"
        "sys.meta_path.insert(0, Block())\n"
        "import maipai_body.app, maipai_body.cli, maipai_body.settings_page, maipai_bot_host.brain_setup.controller\n"
        "from maipai_body.app import _stackchan_selected\n"
        "print('ok')\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=HOST, env={**os.environ, "MAIPAI_HUB_HOST": "1"}, timeout=120)
    assert done.stdout.strip() == "ok", done.stderr[-600:]


def test_the_other_robots_code_is_gone_and_its_sdk_is_never_a_base_dependency():
    text = (HOST / "pyproject.toml").read_text()
    assert not (HOST / "maipai_body" / "bodies" / "reachy_mini").exists() and not (HOST / "maipai_body" / "moves").exists()
    base = "\n".join(l for l in text.split("dependencies = [", 1)[1].split("\n]", 1)[0].splitlines() if not l.strip().startswith("#"))
    assert "reachy" not in base.lower() and "gstreamer" not in base.lower()
    extras = text.split("[project.optional-dependencies]")[1].split("\n[", 1)[0]
    assert "reachy" not in extras.lower()

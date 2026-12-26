"""Shared fixtures: the deterministic suite runs against the stand-in body client."""

from __future__ import annotations

import os

os.environ.setdefault("MAIPAI_NO_USB", "1")  # no test ever opens a real serial port (it resets a robot on the bench into download mode); MAIPAI_ALLOW_HARDWARE=1 plus unsetting this is the deliberate way

import pytest
from maipai_body import expression as _expression  # noqa: F401  (registers the renderers and expression hooks the shared engine reads)
from maipai_body.bodies.fake.client import FakeBodyClient
from maipai_body.bodies.fake.client_profile import FAKE_CLIENT_PROFILE
from maipai_bot_host import seams as _seams
from maipai_bot_host.expression.hooks import ExpressionHooks as _ExpressionHooks
from maipai_bot_host.expression.renderers import register_renderer as _register_renderer
from maipai_bot_host.hal.seam import HeadPose


# The stand-in body is nobody's robot: a neutral id and one plain renderer that answers every primitive with a head target, so the
# host machinery (dashboard, engine, run loop) is tested without any bot's motion code.
def _stand_in_render(primitive, client, profile, *, doa_angle_rad=0.0, real_time=False):
    del real_time
    sign = 1.0 if (doa_angle_rad or 1.0) >= 0 else -1.0
    client.set_target(pose=HeadPose(yaw=sign * 0.2 if primitive in {"glance", "attend", "listen"} else 0.0))


_register_renderer(FAKE_CLIENT_PROFILE.id, _stand_in_render)
_seams.set_expression_hooks(
    FAKE_CLIENT_PROFILE.id,
    _ExpressionHooks(
        renders_on_device=True,
        render_turn_state=lambda cue, client, **kw: None,
        breathes_asleep=False,
    ),
)


@pytest.fixture(autouse=True)
def _end_service_threads():
    """A test that starts host service threads and never sets their stop event must not leave them running."""
    yield
    from maipai_bot_host import service_threads

    service_threads.stop_all(timeout=2.0)


@pytest.fixture(autouse=True)
def _private_host_data_folder(monkeypatch, tmp_path_factory):
    """No test may read or write the real host data folder (pairing file, notes, recent chats): the built-in model's chat memory writes notes there."""
    if not os.environ.get("MAIPAI_BOT_DATA_DIR"):
        monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path_factory.mktemp("host-data")))
    yield


@pytest.fixture(params=["fake"])
def body_client(request):
    """A body client behind the seam: the stand-in that replays recorded frames."""
    yield FakeBodyClient(FAKE_CLIENT_PROFILE)


# ---- the virtual unit (scripts/virtual-unit) needs the host renderer, which is built from a firmware tree on this Mac ----
import os  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO = Path(__file__).resolve().parents[2]
_RENDER = _REPO / ".runs" / "vu-build" / "render"
_VU_FILES = ("test_vu_tools_", "test_virtual_unit")


def _inputs_stamp() -> str:
    """A hash of everything the renderers are built from: the build scripts, the renderer sources and the face patches the overlay applies. When it differs from the
    stamp of the last build, the renderer is stale (the goldens are drawn from the patched code, so a stale renderer fails them for no reason in the code)."""
    import hashlib
    import re

    h = hashlib.sha256()
    vu, fr = _REPO / "scripts" / "virtual-unit", _REPO / "scripts" / "fw-face-render"
    names = [vu / "build-face.sh", vu / "build-screens.sh", vu / "cover_gen.py", vu / "cover_render.cc"] + sorted(p for p in fr.iterdir() if p.is_file())
    listed = re.search(r'FACE_PATCHES="([^"]*)"', (vu / "build-face.sh").read_text())
    names += [_REPO / "firmware" / "patches" / n for n in (listed.group(1).split() if listed else [])]
    for p in names:
        h.update(p.name.encode())
        h.update(p.read_bytes() if p.exists() else b"missing")
    return h.hexdigest()


def _renderer_is_current() -> bool:
    stamp = _REPO / ".runs" / "vu-build" / "inputs.sha"
    return _RENDER.exists() and stamp.exists() and stamp.read_text().strip() == _inputs_stamp()


def _build_renderers() -> str:
    """Builds the face and screens renderers when MAIPAI_BUILD_RENDERER=1 and a firmware tree is on this Mac. Returns a reason when it cannot."""
    ref = subprocess.run([sys.executable, str(_REPO / "scripts" / "ref-tree.py")], capture_output=True, text=True)   # MAIPAI_FW_TREE_ROOT, else main's reference tree
    if ref.returncode != 0:
        return ref.stderr.strip()
    tree = Path(ref.stdout.strip())
    if shutil.which("clang") is None or not (tree / "firmware" / "managed_components").exists():
        return f"needs clang and a built firmware tree (looked at {tree})"
    face_build = _REPO / "scripts" / "fw-face-render" / "build.sh"
    for cmd in (["bash", str(_REPO / "scripts" / "virtual-unit" / "build-face.sh"), str(tree)], ["bash", str(_REPO / "scripts" / "virtual-unit" / "build-screens.sh")]):
        run = subprocess.run(cmd, cwd=_REPO, capture_output=True, text=True)
        if run.returncode != 0 or not face_build.exists():
            return "the renderer build failed: " + (run.stderr or run.stdout)[-300:]
    (_REPO / ".runs" / "vu-build" / "inputs.sha").write_text(_inputs_stamp() + "\n")
    return ""


GAME_RENAME_LIST = Path(__file__).with_name("game_rename_waiting.txt")


def _mark_game_rename_waiting(items):
    """Host tests that read firmware files by their old game names wait for the firmware track's rename (schema/game-names.json).

    Each is xfail (not strict) with one reason; remove the line from game_rename_waiting.txt when firmware fw/faces 06b72ed2 lands on main.
    test_game_rename_marks.py fails when the new firmware files are on main and any line is still here."""
    if not GAME_RENAME_LIST.is_file():
        return
    waiting = {line.strip() for line in GAME_RENAME_LIST.read_text().splitlines() if line.strip()}
    reason = "waits for the firmware track's plain game names (schema/game-names.json); remove when firmware fw/faces 06b72ed2 lands on main"
    for item in items:
        key = f"{Path(str(item.fspath)).relative_to(Path(__file__).parents[1]).as_posix()}::{item.originalname if hasattr(item, 'originalname') else item.name.split('[')[0]}"
        if key in waiting:
            item.add_marker(pytest.mark.xfail(reason=reason, strict=False))


def pytest_collection_modifyitems(config, items):
    _mark_game_rename_waiting(items)
    """The virtual unit tests skip with one clear message when the renderer is not built; MAIPAI_BUILD_RENDERER=1 builds it first (the full suite does)."""
    unit_items = [i for i in items if Path(str(i.fspath)).name.startswith(_VU_FILES)]
    if not unit_items:
        return
    if not _renderer_is_current() and os.environ.get("MAIPAI_BUILD_RENDERER") == "1":   # absent or built from older inputs
        why = _build_renderers()
        if why:
            print(f"\nvirtual unit renderer not built: {why}")
    if not _RENDER.exists():
        skip = pytest.mark.skip(reason="virtual unit renderer not built: run bash scripts/virtual-unit/build-face.sh (needs clang and a firmware tree, see docs/dev/virtual-unit.md) or set MAIPAI_BUILD_RENDERER=1")
        for item in unit_items:
            item.add_marker(skip)

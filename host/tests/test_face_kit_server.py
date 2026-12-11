"""HTTP checks for the local face kit preview endpoint."""
import importlib.util
import json
import pathlib
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("face_kit_render", ROOT / "scripts/virtual-unit/face_kit_render.py")
R = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(R)


def test_face_kit_server_endpoints():
    if not shutil.which("cc"):
        pytest.skip("cc is unavailable")
    try:
        R.header_text()
    except SystemExit:
        pytest.skip("firmware parts core header is unavailable")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/virtual-unit/face_kit_server.py"), "--port", str(port)], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = "http://127.0.0.1:%d" % port
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(base + "/health", timeout=0.2).close(); break
            except Exception:
                if proc.poll() is not None: pytest.fail("face kit server exited during startup")
                time.sleep(0.05)
        def get(path):
            return urllib.request.urlopen(base + path, timeout=5).read()
        health = json.loads(get("/health")); assert health["ok"] and health["frames"] == 12
        recipes = json.loads(get("/recipes")); assert any(x["name"] == "atlas-L1" for x in recipes)
        assert any(x["name"] == "iris" and x["kind"] == "character" for x in recipes)
        poses = json.loads(get("/poses")); assert len(poses) == 12 and poses[0] == {"id": 0, "name": "neutral"}
        images = []
        for i in range(12):
            raw = get("/face.png?recipe=atlas-L1&pose=%d" % i)
            assert raw[:8] == b"\x89PNG\r\n\x1a\n"
            assert int.from_bytes(raw[16:20], "big") == 320 and int.from_bytes(raw[20:24], "big") == 240
            images.append(raw)
        assert images[0] != images[1]
        custom = get("/face.png?ids=1,1,1,0,0,0,0,0,0,0,0,0,0&palette=teal&pose=neutral")
        assert custom[:8] == b"\x89PNG\r\n\x1a\n"
        with pytest.raises(urllib.error.HTTPError) as e:
            get("/face.png?recipe=missing&pose=neutral")
        assert e.value.code == 400
        assert e.value.read().decode() == "Unknown recipe 'missing'. Open /recipes for the names."
    finally:
        proc.terminate(); proc.wait(timeout=5)


def test_emotion_variant_and_shift_queries():
    if not shutil.which("cc"):
        pytest.skip("cc is unavailable")
    import importlib.util as _iu
    spec = _iu.spec_from_file_location("face_kit_render_t", ROOT / "scripts/virtual-unit/face_kit_render.py")
    mod = _iu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    data = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    assert len(data["emotions"]) >= 29
    poses, name = mod.emotion_poses(data, "love")
    assert name == "loving" and poses[0] == data["emotions"]["loving"]["eyes"]
    assert mod.emotion_poses(data, "closing")[1] == "sleepy"
    try:
        mod.emotion_poses(data, "nope")
        raise AssertionError("an unknown emotion must be refused")
    except ValueError as err:
        assert str(err) == "Unknown emotion 'nope'. Open /faces for the names."
    pals = mod.variant_palettes(data, "glow", "angry")
    assert pals["glow"] != data["palettes"]["glow"]
    assert mod.variant_palettes(data, "oval", "angry")["oval"] == data["palettes"]["oval"]
    try:
        mod.apply_query(data, {"palette": "glow"}, {"dx": ["40"]})
        raise AssertionError("dx 40 must be refused")
    except ValueError as err:
        assert str(err) == "dx and dy are whole numbers from -12 to 12."
    ppm = b"P6\n4 2\n255\n" + bytes(range(24))
    shifted = mod.shift_ppm(ppm, 1, 0, (9, 9, 9))
    assert shifted.split(b"255\n", 1)[1][:3] == bytes((9, 9, 9)) and len(shifted) == len(ppm)

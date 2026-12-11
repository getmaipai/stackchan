"""The robot look mirror: /robot-look fetches the host's look route, /look-state answers with the playground's own look."""
import importlib.util
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts/virtual-unit"

HOST_JSON = {
    "host": {"recipe": "atlas", "label": "Atlas", "ids": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14],
             "palette565": [1] * 17, "palette": "teal", "pack_version": 11, "set_at": "2026-01-01T00:00:00Z"},
    "unit": {"recipe": "atlas", "label": "Atlas", "note": "on the unit"},
    "agree": True,
    "note": "the host and the unit agree",
}


@pytest.fixture(scope="module")
def base_url():
    spec = importlib.util.spec_from_file_location("vu_view_robot_look_tests", VU / "view.py")
    view = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(VU))
    spec.loader.exec_module(view)
    server = view.ThreadingHTTPServer(("127.0.0.1", 0), view.Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


# the shape the real host answers: ids and colors as comma strings, the unit's own report is what the robot shows, the host record can be stale
REAL_JSON = {"ok": True, "agree": False,
             "host": {"recipe": "stock", "label": "Atlas", "ids": "11,0,7,0,0,0,0,0,0,0,0,0,1", "palette": "080808,000400,101418,f7f3f7,080808,080808,ffffff,f7f3f7,f7f3f7,ff8ea5,fffbf7,5a6163,b5b6b5,212429,000400,f7efe7,949294", "pack_version": 10},
             "unit": {"state": "ready", "source": "set", "recipe": "", "ids": "2,1,1,0,3,2,0,0,0,0,0,0,1",
                      "palette": "218e94,082429,186d73,fffbf7,294d8c,101021,ffffff,082c29,082429,ff8ea5,fffbf7,73b6bd,bddfde,ffdba5,104d52,f7efe7,9ccbce", "pack_version": 11},
             "note": "The robot shows a different face than this host recorded."}


class StubHost(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/look":
            body = json.dumps(HOST_JSON).encode()
        elif self.path == "/real":
            body = json.dumps(REAL_JSON).encode()
        else:
            body = b'{"error": "boom"}'
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def stub_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubHost)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def get(base, path):
    return json.loads(urllib.request.urlopen(base + path, timeout=30).read())


def test_robot_look_unset(base_url, monkeypatch):
    monkeypatch.delenv("MAIPAI_ROBOT_LOOK_URL", raising=False)
    data = get(base_url, "/robot-look")
    assert data == {"available": False, "reason": "Set MAIPAI_ROBOT_LOOK_URL to the host's look route to mirror the robot."}


def test_robot_look_from_host(base_url, stub_url, monkeypatch):
    monkeypatch.setenv("MAIPAI_ROBOT_LOOK_URL", stub_url + "/look")
    data = get(base_url, "/robot-look")
    assert data["available"] is True
    assert data["host"]["recipe"] == "atlas"
    assert data["host"]["pack_version"] == 11
    assert data["recorded"]["recipe"] == "atlas"
    assert data["unit"]["note"] == "on the unit"
    assert data["agree"] is True
    assert data["note"] == "the host and the unit agree"


def test_robot_look_host_error(base_url, stub_url, monkeypatch):
    monkeypatch.setenv("MAIPAI_ROBOT_LOOK_URL", stub_url + "/bad")
    data = get(base_url, "/robot-look")
    assert data["available"] is False
    assert "500" in data["reason"]


def test_robot_look_closed_port(base_url, monkeypatch):
    monkeypatch.setenv("MAIPAI_ROBOT_LOOK_URL", "http://127.0.0.1:1/look")
    data = get(base_url, "/robot-look")
    assert data["available"] is False
    assert data["reason"]


def test_look_state_recipe(base_url):
    data = get(base_url, "/look-state?recipe=atlas")
    assert data["recipe"] == "atlas"
    assert len(data["ids"]) in (13, 14)
    assert len(data["palette565"]) == 17 and all(isinstance(v, int) for v in data["palette565"])
    assert isinstance(data["pack_version"], int)
    assert data["source"] == "playground"


def test_look_state_unknown_recipe(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        get(base_url, "/look-state?recipe=missing")
    assert err.value.code == 400
    assert err.value.read().decode() == "Unknown recipe 'missing'. Open /faces for the names."


def test_robot_look_not_in_remote_gate():
    assert "/robot-look" not in (VU / "remote_gate.py").read_text()


def test_the_mirror_script_is_wired_and_gated():
    html = (ROOT / "scripts/virtual-unit/view.html").read_text()
    assert 'id="mirror-on"' in html and "/mirror.js" in html and "initMirror" in html and 'id="mirror-strip"' in html
    assert '"/mirror.js"' in (ROOT / "scripts/virtual-unit/view.py").read_text()
    gate = (ROOT / "scripts/virtual-unit/remote_gate.py").read_text()
    assert '"/mirror.js"' in gate and "/robot-look" not in gate


def test_the_mirror_decision_logic():
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    prog = """
const fs=require('fs'),vm=require('vm');const ctx={};vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[1],'utf8')+';',ctx);
const a={ids:[2,1,1,0,3,2,0,0,0,0,0,0,1,1],palette565:[1,2,3],pack_version:11,label:'Atlas'};
const b=JSON.parse(JSON.stringify(a));b.ids[4]=0;
const c=JSON.parse(JSON.stringify(a));c.pack_version=10;
console.log(JSON.stringify({same:ctx.mirrorSame(a,JSON.parse(JSON.stringify(a))),ids:ctx.mirrorSame(a,b),ver:ctx.mirrorSame(a,c),none:ctx.mirrorSame(null,a),
 sum:ctx.mirrorSummary(a,a,true),sum2:ctx.mirrorSummary(a,b,false),sum3:ctx.mirrorSummary(null,a,true)}));"""
    out = subprocess.run([node, "-e", prog, str(ROOT / "scripts/virtual-unit/mirror.js")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["same"] is True and got["ids"] is False and got["ver"] is False and got["none"] is False
    assert "same" in got["sum"] and "differs" in got["sum2"] and "detached" in got["sum2"] and got["sum3"] == "Robot: not connected"


def test_the_real_host_shape_is_normalized_and_the_units_report_wins(base_url, stub_url, monkeypatch):
    monkeypatch.setenv("MAIPAI_ROBOT_LOOK_URL", stub_url + "/real")
    data = get(base_url, "/robot-look")
    assert data["available"] is True
    assert data["host"]["recipe"] == "atlas" and data["host"]["pack_version"] == 11, "the robot shows the full Atlas whatever the host recorded"
    assert data["host"]["ids"][:6] == [2, 1, 1, 0, 3, 2] and len(data["host"]["palette565"]) == 17
    assert data["recorded"]["recipe"] != "atlas" and data["agree"] is False

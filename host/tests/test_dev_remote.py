"""Dev routes away from home (Stage 4 step 28, docs/design/dev-remote.md): the dev update routes are reachable with the settings-token login only
when MAIPAI_DEV_REMOTE=1 (default off); an unauthenticated call is refused; pictures and the tool route stay on the host computer.
A request that names another Host counts as not local, so a loopback client stands in for a laptop."""

from __future__ import annotations

import base64
import http.client
import json
import os
from pathlib import Path

import pytest

from maipai_bot_host import local_guard
from maipai_body.settings_page import TOKEN_ACCESS
from maipai_bot_host.settings_server import SettingsServer
from test_dev_ota import ROOT, UNIT, _backend, home, sign  # noqa: F401  (home is a fixture)

AWAY = {"Host": "192.0.2.50:9782"}


@pytest.fixture
def server(tmp_path, monkeypatch, home):  # noqa: F811
    pushed: list = []
    backend = _backend(tmp_path, pushed)
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    monkeypatch.setenv("MAIPAI_DEV_RELEASE_DIR", str(home))
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("MAIPAI_DEV_REMOTE", raising=False)
    auth = local_guard.SettingsAuth(tmp_path / "settings-token")
    srv = SettingsServer(backend, "127.0.0.1", 0, auth=auth)
    srv.start()
    srv.pushed = pushed
    yield srv
    srv.stop()


def call(srv, method, path, body=None, token=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
    h = {**AWAY, **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body)
        h["Content-Type"] = "application/json"
    conn.request(method, path, body=data, headers=h)
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, {}


STATUS = f"/api/stackchan/unit/{UNIT}/dev/ota/status"


def test_unauthenticated_calls_are_refused_even_with_the_switch_on(server, monkeypatch):
    monkeypatch.setenv("MAIPAI_DEV_REMOTE", "1")
    assert call(server, "GET", STATUS)[0] == 401
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/ota", {"folder": "x"})[0] == 401
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/ota/upload", {"files": {}})[0] == 401
    assert call(server, "GET", STATUS, token="wrong-token")[0] == 401


def test_a_signed_in_laptop_is_refused_while_the_switch_is_off(server):
    status, answer = call(server, "GET", STATUS, token=server.auth.token)
    assert status == 403 and "MAIPAI_DEV_REMOTE=1" in answer["error"]
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/ota/upload", {"files": {"a": "AA=="}}, token=server.auth.token)[0] == 403


def test_with_the_switch_on_status_works_and_pictures_and_tools_stay_home(server, monkeypatch):
    monkeypatch.setenv("MAIPAI_DEV_REMOTE", "1")
    tok = server.auth.token
    assert call(server, "GET", STATUS, token=tok)[0] == 200
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/look", {}, token=tok)[0] == 403
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/tool", {"name": "tools/list"}, token=tok)[0] == 403
    assert call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/asset", {}, token=tok)[0] == 403


def test_upload_then_update_from_away(server, monkeypatch, home, tmp_path):  # noqa: F811
    monkeypatch.setenv("MAIPAI_DEV_REMOTE", "1")
    tok = server.auth.token
    # signed on "the laptop": a different home folder than the host's
    laptop = tmp_path / "laptop"
    laptop.mkdir()
    os.chmod(laptop, 0o700)
    (laptop / "dev-release-key.pem").write_bytes((home / "dev-release-key.pem").read_bytes())
    folder = sign(laptop, tmp_path, 10200)
    files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in folder.iterdir() if p.is_file()}
    status, answer = call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/ota/upload", {"files": files}, token=tok)
    assert status == 200, answer
    assert Path(answer["folder"]).is_relative_to((home / "ota").resolve())
    status, answer2 = call(server, "POST", f"/api/stackchan/unit/{UNIT}/dev/ota", {"folder": answer["folder"]}, token=tok)
    assert status == 200 and answer2["build"] == 10200 and len(server.pushed) == 1


def test_upload_refuses_bad_names_tampered_images_and_oversize(server, monkeypatch, home, tmp_path):  # noqa: F811
    monkeypatch.setenv("MAIPAI_DEV_REMOTE", "1")
    tok = server.auth.token
    path = f"/api/stackchan/unit/{UNIT}/dev/ota/upload"
    assert call(server, "POST", path, {"files": {"../x": "AA=="}}, token=tok)[0] == 400
    assert call(server, "POST", path, {"files": {"a.bin": "not base64!"}}, token=tok)[0] == 400
    folder = sign(home, tmp_path, 10300)
    files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in folder.iterdir() if p.is_file()}
    image = next(n for n in files if n.endswith(".bin"))
    files[image] = base64.b64encode(b"tampered" * 600).decode()
    status, answer = call(server, "POST", path, {"files": files}, token=tok)
    assert status == 400 and "does not match" in answer["error"]
    assert not list((home / "ota").glob("upload-*"))  # a refused upload leaves nothing behind
    big = {"files": {"a.bin": base64.b64encode(b"\0" * 4_300_000).decode()}}
    assert call(server, "POST", path, big, token=tok)[0] == 413


def test_backend_gate_levels(tmp_path, monkeypatch):
    backend = _backend(tmp_path, [])
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    monkeypatch.delenv("MAIPAI_DEV_REMOTE", raising=False)
    assert backend.route_get(STATUS, "en", TOKEN_ACCESS)[0] == 403
    monkeypatch.setenv("MAIPAI_DEV_REMOTE", "1")
    assert backend.route_get(STATUS, "en", TOKEN_ACCESS)[0] == 200
    assert backend.route_get(STATUS, "en", False)[0] == 403

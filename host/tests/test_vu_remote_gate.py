"""The playground remote gate runs before any virtual unit route."""
import http.client
import importlib.util
import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts" / "virtual-unit"
SPEC = importlib.util.spec_from_file_location("vu_remote_view", VU / "view.py")
VIEW = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VIEW
SPEC.loader.exec_module(VIEW)


def request(server, method="GET", path="/", headers=None, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    data = response.read()
    result = response.status, dict(response.getheaders()), data
    conn.close()
    return result


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_PLAYGROUND_REMOTE", "1")
    monkeypatch.setenv("MAIPAI_LAB_DATA", str(tmp_path / "lab"))
    monkeypatch.setenv("HOME", str(tmp_path))
    gate = VIEW.remote_gate_module.RemoteGate(8780, host="robot.example.ts.net")
    VIEW.REMOTE_GATE = gate
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd, gate
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)
        VIEW.REMOTE_GATE = None


def tailnet(extra=None):
    return {"Tailscale-User-Login": "owner@example.com", **(extra or {})}


def get_cookie(server, gate):
    status, headers, _ = request(server, "GET", f"/auth?key={gate.key}", tailnet())
    assert status == 302
    cookie = headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=Strict" in cookie
    assert headers["Cache-Control"] == "no-store"
    return cookie.split(";", 1)[0]


def test_remote_gate_auth_allowlist_restrictions_and_session_persistence(server, tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_LAB_HOST", "http://127.0.0.1:1")
    httpd, gate = server
    line = gate.link_file.read_text()
    assert line == f"Remote link (valid 15 minutes, one use): https://robot.example.ts.net:8780/auth?key={gate.key}\n"
    assert gate.link_file.stat().st_mode & 0o777 == 0o600
    assert gate.link_file.parent.stat().st_mode & 0o777 == 0o700
    assert request(httpd, headers=tailnet())[0] == 401
    assert request(httpd, "GET", "/auth?key=wrong", tailnet())[0] == 401
    cookie = get_cookie(httpd, gate)
    session = cookie.partition("=")[2]
    assert session
    assert request(httpd, "GET", f"/auth?key={gate.key}", tailnet())[0] == 401
    assert request(httpd, headers={"Host": f"127.0.0.1:{httpd.server_port}"})[0] == 200
    assert request(httpd, headers={"Host": f"[::1]:{httpd.server_port}"})[0] == 200
    for path in ("/", "/frame.png", "/faces", "/lab-health"):
        status, headers, _ = request(httpd, "GET", path, {**tailnet(), "Cookie": cookie})
        assert status == 200, path
        assert headers["X-Content-Type-Options"] == "nosniff"
    assert request(httpd, "GET", "/unknown", {**tailnet(), "Cookie": cookie})[0] == 403
    for method, path in (("GET", "/backends"), ("POST", "/backend")):
        status, _, body = request(httpd, method, path, {**tailnet(), "Cookie": cookie}, b"{}" if method == "POST" else None)
        assert status == 403 and b"The real robot is only reachable from the Mac itself." in body
    monkeypatch.setattr(VIEW, "backend_status", lambda: {"id": "robot-1", "kind": "real", "live": True})
    status, _, body = request(httpd, "POST", "/call", {**tailnet(), "Cookie": cookie}, b"{}")
    assert status == 403 and b"The real robot is only reachable from the Mac itself." in body
    status, _, body = request(httpd, "GET", "/remote-status", tailnet())
    assert status == 404
    assert json.loads(request(httpd, "GET", "/remote-status")[2]) == {"remote": True}
    status, _, body = request(httpd, "POST", "/remote-newlink", tailnet(), b"{}")
    assert status == 404
    status, _, new_line = request(httpd, "POST", "/remote-newlink", body=b"{}")
    assert status == 200 and new_line.decode().startswith("Remote link (valid 15 minutes, one use):")
    assert gate.link_file.stat().st_mode & 0o777 == 0o600
    assert gate.session_file.stat().st_mode & 0o777 == 0o600

    restored = VIEW.remote_gate_module.RemoteGate(8780, host="robot.example.ts.net", data_dir=gate.data_dir)
    VIEW.REMOTE_GATE = restored
    status, _, _ = request(httpd, "GET", "/", {**tailnet(), "Cookie": cookie})
    assert status == 200


def test_off_mode_is_unchanged_and_loopback_remote_helpers_work(tmp_path, monkeypatch):
    monkeypatch.delenv("MAIPAI_PLAYGROUND_REMOTE", raising=False)
    monkeypatch.setenv("MAIPAI_LAB_DATA", str(tmp_path / "lab"))
    gate = VIEW.remote_gate_module.RemoteGate(8780)
    VIEW.REMOTE_GATE = gate
    server = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert request(server, headers=tailnet())[0] == 200
        status, _, body = request(server, "GET", "/remote-status")
        assert status == 200 and json.loads(body) == {"remote": False}
        assert request(server, "POST", "/remote-newlink", body=b"{}")[0] == 404
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)
        VIEW.REMOTE_GATE = None


def test_startup_prints_link_and_does_not_log_credentials(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MAIPAI_PLAYGROUND_REMOTE", "1")
    monkeypatch.setenv("MAIPAI_LAB_DATA", str(tmp_path / "lab"))
    monkeypatch.setenv("HOME", str(tmp_path))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        gate = VIEW.start_remote_gate(httpd.server_port)
        output = capsys.readouterr().out.strip()
        assert output.startswith("Remote link (valid 15 minutes, one use): https://HOSTNAME:")
        port_match = re.search(r":(\d+)/auth\?key=([^\s]+)$", output)
        assert port_match, output
        assert int(port_match.group(1)) == httpd.server_port
        key = port_match.group(2)
        assert gate.link_file.stat().st_mode & 0o777 == 0o600
        connection = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=3)
        connection.request("GET", f"/auth?key={key}", headers={"Tailscale-User-Login": "owner@example.com"})
        response = connection.getresponse()
        assert response.status == 302
        session = response.getheader("Set-Cookie").split("=", 1)[1].split(";", 1)[0]
        response.read(); connection.close()
    finally:
        httpd.shutdown(); httpd.server_close(); thread.join(timeout=2)
        VIEW.REMOTE_GATE = None
    captured = capsys.readouterr()
    logs = captured.out + captured.err
    assert key not in logs
    assert session not in logs


def test_expired_key_and_new_link_are_one_use(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_PLAYGROUND_REMOTE", "1")
    monkeypatch.setenv("MAIPAI_LAB_DATA", str(tmp_path / "lab"))
    now = [1000.0]
    gate = VIEW.remote_gate_module.RemoteGate(8780, data_dir=tmp_path / "lab", clock=lambda: now[0])
    server = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    VIEW.REMOTE_GATE = gate
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        now[0] += 901
        assert request(server, "GET", f"/auth?key={gate.key}", tailnet())[0] == 401
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)
        VIEW.REMOTE_GATE = None

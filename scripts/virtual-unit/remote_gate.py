"""One-time-link and request gate for the virtual unit viewer."""
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

LOGIN_REQUIRED = "This playground link needs a key. Ask for a new one-time link on the Mac that runs the playground."
BAD_LINK = "That link has already been used or has expired. Ask for a new one-time link."
DENIED = "This address only allows the simulation, the face picker and the voice bridge."
REAL_ROBOT = DENIED + " The real robot is only reachable from the Mac itself."
GET_PATHS = {
    "/", "/view3d.js", "/talk.js", "/face_picker.js", "/face_motion.js", "/face_review.js", "/face_anim.js", "/face_v2.js", "/mirror.js", "/kit-animation-spec.json", "/kitlayer.png", "/kitresolve.json", "/tabs.js", "/systems_tab.js", "/systems.json", "/view.css",
    "/physics.js", "/physics/model.xml", "/physics/robot.json", "/physics/engine.json",
    "/model/stackchan.glb", "/model/stackchan.web.glb", "/affiliation.json", "/about",
    "/frame.png", "/kitface.png", "/faces", "/unit-kit", "/state", "/tools", "/log",
    "/scenarios", "/talk/state", "/lab-health",
}
POST_PATHS = {"/touch", "/call", "/hw", "/imu", "/imu/off", "/scenario", "/record", "/kit-face"}
BRIDGE_PATHS = {"/bridge/unit/start", "/bridge/unit/stop", "/bridge/unit/uplink", "/bridge/unit/wake", "/bridge/unit/events"}


def _secure_write(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.parent.chmod(0o700)
    except OSError:
        pass
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(content)
    path.chmod(0o600)


class RemoteGate:
    def __init__(self, port, host=None, data_dir=None, clock=time.time):
        self.enabled = os.environ.get("MAIPAI_PLAYGROUND_REMOTE") == "1"
        self.port = int(port)
        self.host = host or os.environ.get("MAIPAI_PLAYGROUND_HOST", "HOSTNAME")
        self.data_dir = Path(data_dir or os.environ.get("MAIPAI_LAB_DATA", Path.home() / ".config/maipai/lab")).expanduser()
        self.clock = clock
        self.key = None
        self.key_expiry = 0
        self.key_used = True
        self.sessions = {}
        self.link_file = self.data_dir / "playground-remote-link.txt"
        self.session_file = self.data_dir / "playground-remote-sessions.json"
        if self.enabled:
            self._load_sessions()
            self.new_link()

    def _load_sessions(self):
        try:
            raw = json.loads(self.session_file.read_text(encoding="utf-8"))
            now = self.clock()
            self.sessions = {str(k): float(v) for k, v in raw.items() if float(v) > now}
        except (OSError, ValueError, TypeError):
            self.sessions = {}

    def _save_sessions(self):
        _secure_write(self.session_file, json.dumps(self.sessions, separators=(",", ":")) + "\n")

    def new_link(self):
        self.key = secrets.token_urlsafe(24)
        self.key_expiry = self.clock() + 15 * 60
        self.key_used = False
        line = f"Remote link (valid 15 minutes, one use): https://{self.host}:{self.port}/auth?key={self.key}"
        _secure_write(self.link_file, line + "\n")
        return line

    @staticmethod
    def is_tailnet(handler):
        host = (urlsplit("//" + handler.headers.get("Host", "")).hostname or "").lower()
        return bool(handler.headers.get("Tailscale-User-Login") or handler.headers.get("X-Forwarded-For") or host not in ("127.0.0.1", "localhost", "::1"))

    @staticmethod
    def is_loopback(handler):
        return handler.client_address[0] in ("127.0.0.1", "::1")

    def _session_valid(self, handler):
        value = handler.cookies.get("mpg")
        expiry = self.sessions.get(value) if value else None
        if expiry and expiry > self.clock():
            return True
        if value and expiry:
            self.sessions.pop(value, None)
            self._save_sessions()
        return False

    def authorize(self, handler, method, path, query):
        """Return (handled, tailnet). A handled request already received its response."""
        tailnet = self.is_tailnet(handler)
        handler._remote_tailnet = tailnet
        if path in ("/remote-status", "/remote-newlink"):
            if tailnet or not self.is_loopback(handler):
                handler._send(b"not found", "text/plain; charset=utf-8", 404)
                return True, tailnet
            if path == "/remote-status" and method == "GET":
                handler._send(json.dumps({"remote": self.enabled}).encode(), "application/json")
            elif path == "/remote-newlink" and method == "POST" and self.enabled:
                line = self.new_link()
                handler._send(line.encode(), "text/plain; charset=utf-8")
            else:
                handler._send(b"not found", "text/plain; charset=utf-8", 404)
            return True, tailnet
        if not self.enabled:
            return False, tailnet
        if not tailnet:
            return False, tailnet
        if method == "GET" and path == "/auth":
            values = parse_qs(query, keep_blank_values=True).get("key", [])
            candidate = values[0] if values else ""
            valid = bool(self.key and not self.key_used and self.clock() < self.key_expiry and hmac.compare_digest(candidate, self.key))
            if not valid:
                handler._send(BAD_LINK.encode(), "text/plain; charset=utf-8", 401, no_store=True)
                return True, tailnet
            self.key_used = True
            session = secrets.token_urlsafe(32)
            self.sessions[session] = self.clock() + 24 * 60 * 60
            self._save_sessions()
            handler.send_response(302)
            handler.send_header("Location", "/")
            handler.send_header("Set-Cookie", f"mpg={session}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=86400")
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.end_headers()
            return True, tailnet
        handler.cookies = {}
        cookie = handler.headers.get("Cookie", "")
        for item in cookie.split(";"):
            name, sep, value = item.strip().partition("=")
            if sep and name == "mpg":
                handler.cookies[name] = value
        if not self._session_valid(handler):
            handler._send(LOGIN_REQUIRED.encode(), "text/plain; charset=utf-8", 401)
            return True, tailnet
        allowed = path in (GET_PATHS if method == "GET" else POST_PATHS if method == "POST" else set())
        if path in BRIDGE_PATHS:
            allowed = True
        if path in ("/backends", "/backend"):
            allowed = False
            handler._send(REAL_ROBOT.encode(), "text/plain; charset=utf-8", 403)
            return True, tailnet
        if method == "POST" and path == "/call":
            active = handler._backend_status_callback()
            if active.get("id") != "sim" or active.get("kind") != "simulation" or active.get("live"):
                handler._send(REAL_ROBOT.encode(), "text/plain; charset=utf-8", 403)
                return True, tailnet
        if not allowed:
            handler._send(DENIED.encode(), "text/plain; charset=utf-8", 403)
            return True, tailnet
        return False, tailnet

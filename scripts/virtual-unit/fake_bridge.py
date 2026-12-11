#!/usr/bin/env python3
"""Offline stand-in for the lab virtual-unit voice bridge."""
import argparse
import base64
import json
import math
import queue
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = "/api/stackchan/dev/virtual/"
CLIENTS = set()
LOCK = threading.Lock()


def emit(event):
    line = ("data: " + json.dumps(event, separators=(",", ":")) + "\n\n").encode()
    with LOCK:
        clients = tuple(CLIENTS)
    for client in clients:
        try:
            client.put_nowait(line)
        except queue.Full:
            pass


def canned_turn():
    for event in ({"type": "state", "state": "listening"},
                  {"type": "caption", "who": "robot", "text": "Hello from the virtual robot."},
                  {"type": "state", "state": "thinking"},
                  {"type": "expression", "name": "thinking"},
                  {"type": "state", "state": "speaking"}):
        emit(event)
    for start in (0, 2400):
        pcm = b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 440 * (start + i) / 16000))) for i in range(2400))
        emit({"type": "tts_audio", "pcm_b64": base64.b64encode(pcm).decode(), "rate": 16000})
    emit({"type": "tts_stop"})
    emit({"type": "turn_done", "ms": 300})
    emit({"type": "state", "state": "idle"})


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, value, code=200):
        body = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == BASE + "unit/state":
            return self.send_json({"ok": True})
        if self.path != BASE + "unit/events":
            return self.send_json({"text": "Not found"}, 404)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        client = queue.Queue(maxsize=128)
        with LOCK:
            CLIENTS.add(client)
        try:
            while True:
                self.wfile.write(client.get())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with LOCK:
                CLIENTS.discard(client)

    def do_POST(self):
        if self.path not in (BASE + "unit/start", BASE + "unit/stop", BASE + "unit/uplink", BASE + "unit/wake"):
            return self.send_json({"text": "Not found"}, 404)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path.endswith("/wake") or (self.path.endswith("/uplink") and body.get("final")):
            threading.Thread(target=canned_turn, daemon=True).start()
        return self.send_json({"ok": True, "device_id": body.get("device_id", "throwaway-virtual-unit")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9783)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Fake virtual bridge listening on http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

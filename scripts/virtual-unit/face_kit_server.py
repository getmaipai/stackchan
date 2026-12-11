#!/usr/bin/env python3
"""Local HTTP endpoint for the face kit lab preview."""
import argparse
import json
import os
import pathlib
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import face_kit_render as R

ROOT = pathlib.Path(__file__).resolve().parents[2]
KIT = ROOT / "host/tests/golden/face-kit"
OUT = ROOT / ".runs/face-kit-server"


class Lab:
    def __init__(self):
        self.data = json.loads((KIT / "recipes.json").read_text())
        self.exe = R.build(OUT)
        self.pack = KIT / "kit.mpk2"
        self.cache = {}
        self.recipes = {r["name"]: r for r in self.data["recipes"] + self.data.get("friends", []) + self.data["ladder"] + self.data["calm"]}
        self.demo = self.data["demo"]["name"]

    def render(self, ids, palette, pose, q=None, group_pct=100):
        extra = R.apply_query(self.data, {"palette": palette}, q or {})
        key = (tuple(ids), palette, tuple(pose) if isinstance(pose, (list, tuple)) else pose, tuple(extra[0] or ()), extra[2], extra[3],
               (q or {}).get("variant", [""])[0])
        if key not in self.cache:
            rec = {"ids": ids, "palette": palette, "group_pct": group_pct}
            ppm = R.render_with(self.exe, self.pack, rec, self.data, pose, OUT / "tmp.ppm", self.data["frames"], extra)
            self.cache[key] = R.ppm_to_png(ppm)
        return self.cache[key]


def create_handler(lab):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, content_type="application/json"):
            raw = body if isinstance(body, bytes) else body.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def error(self, kind, name):
            self.reply(400, "Unknown %s '%s'. Open /recipes for the names." % (kind, name), "text/plain; charset=utf-8")

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/health":
                return self.reply(200, json.dumps({"ok": True, "recipes": len(lab.recipes), "frames": 12}))
            if u.path == "/recipes":
                items = [{"name": x["name"], "kind": x["kind"], "character": x.get("character"), "level": x.get("level")}
                         for x in lab.data["recipes"] + lab.data.get("friends", []) + lab.data["ladder"] + lab.data["calm"]]
                return self.reply(200, json.dumps(items))
            if u.path == "/poses":
                return self.reply(200, json.dumps([{"id": v["id"], "name": name} for name, v in lab.data["frames"].items()]))
            if u.path != "/face.png":
                return self.reply(404, "Not found.", "text/plain; charset=utf-8")
            if "poses" in q:
                raw_poses = q["poses"][0].split(",")
                try:
                    pose = [int(x) for x in raw_poses]
                except ValueError:
                    return self.error("poses", q["poses"][0])
                if len(pose) != 14 or any(x < 0 or x > 15 for x in pose):
                    return self.error("poses", q["poses"][0])
            else:
                pose_arg = q.get("pose", ["neutral"])[0]
                try:
                    pose = int(pose_arg)
                    pose = next(name for name, value in lab.data["frames"].items() if value["id"] == pose)
                except ValueError:
                    pose = pose_arg
                except StopIteration:
                    return self.error("pose", pose_arg)
                if pose not in lab.data["frames"]:
                    return self.error("pose", pose_arg)
            if "ids" in q:
                raw_ids = q["ids"][0].split(",")
                try:
                    ids = [int(x) for x in raw_ids]
                except ValueError:
                    return self.error("ids", q["ids"][0])
                if len(ids) != 13 or any(i < 0 or i > 255 for i in ids):
                    return self.error("ids", q["ids"][0])
                ids.append(1)
                palette = q.get("palette", [""])[0]
                if palette not in lab.data["palettes"]:
                    return self.error("palette", palette)
            else:
                name = q.get("recipe", [lab.demo])[0]
                if name not in lab.recipes:
                    return self.error("recipe", name)
                rec = lab.recipes[name]
                ids = rec["ids"]
                palette = rec["palette"]
            try:
                return self.reply(200, lab.render(ids, palette, pose, q), "image/png")
            except ValueError as e:
                return self.reply(400, str(e), "text/plain; charset=utf-8")
            except SystemExit as e:
                return self.reply(500, str(e), "text/plain; charset=utf-8")

        def log_message(self, _fmt, *_args):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("FACE_KIT_PORT", "8795")), help="port on 127.0.0.1 (default 8795, or FACE_KIT_PORT; 8765 and 8766 belong to the lab host)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    lab = Lab()
    if args.selftest:
        for name in lab.data["frames"]:
            data = lab.render(lab.data["demo"]["ids"], lab.data["demo"]["palette"], name)
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise SystemExit("The renderer did not return a PNG for pose %s." % name)
        return 0
    server = ThreadingHTTPServer(("127.0.0.1", args.port), create_handler(lab))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

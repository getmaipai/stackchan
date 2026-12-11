"""`stackchan logs` and `stackchan look`: read the bench robot through the lab host (MAIPAI_DEV_UNIT_TOOLS=1), no cable.

The lab host answers only on this computer's own address, so from another machine on the home network open a tunnel first
(`ssh -L 9782:127.0.0.1:9782 <host computer>`) and keep the default address, or set MAIPAI_LAB_URL to where the tunnel ends."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import quote

DEFAULT_LAB = "http://127.0.0.1:9782"


def lab_url(arg: str | None = None) -> str:
    return (arg or os.environ.get("MAIPAI_LAB_URL") or DEFAULT_LAB).rstrip("/")


def pick_unit(arg: str | None) -> str:
    """The robot id: the flag, MAIPAI_DEV_UNIT, or the only paired robot on this computer."""
    unit = arg or os.environ.get("MAIPAI_DEV_UNIT")
    if unit:
        return unit.lower()
    from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore, default_pairing_path

    devices = list(PairingStore(default_pairing_path()).paired_devices())
    if len(devices) != 1:
        raise SystemExit("Say which robot: --unit DEVICE_ID or the MAIPAI_DEV_UNIT variable (run `stackchan units` for the ids).")
    return str(devices[0]).lower()


def get_json(url: str, timeout: float = 60.0) -> tuple[int, dict[str, Any]]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 (the lab address the person gave)
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read().decode("utf-8") or "{}")
        except ValueError:
            return error.code, {"error": f"The lab host answered HTTP {error.code}."}
    except (urllib.error.URLError, OSError) as error:
        return 0, {"error": f"The lab host at {url.split('/api/')[0]} did not answer ({error}). Start it with bash scripts/run-host-lab.sh --keep-data, or set MAIPAI_LAB_URL."}


def post_json(url: str, body: dict[str, Any], timeout: float = 120.0) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read().decode("utf-8") or "{}")
        except ValueError:
            return error.code, {"error": f"The lab host answered HTTP {error.code}."}
    except (urllib.error.URLError, OSError) as error:
        return 0, {"error": f"The lab host at {url.split('/api/')[0]} did not answer ({error}). Start it with bash scripts/run-host-lab.sh --keep-data, or set MAIPAI_LAB_URL."}


def run_logs(args: Any) -> int:
    unit = pick_unit(args.unit)
    status, payload = get_json(f"{lab_url(args.lab_url)}/api/stackchan/unit/{quote(unit)}/dev/logs?lines={int(args.lines)}")
    if status != 200 or not payload.get("ok"):
        print(payload.get("error", "The robot gave no log lines. Check that it is connected, then try again."), file=sys.stderr)
        return 1
    if payload.get("lost"):
        print("(older lines were overwritten in the robot's memory)", file=sys.stderr)
    print("\n".join(payload["lines"]))
    return 0


def run_look(args: Any) -> int:
    """`stackchan look`: the screen and the camera picture side by side in one PNG outside the repository (the household's picture is never saved by the host)."""
    import base64
    from datetime import datetime, timezone
    from pathlib import Path

    from maipai_body import unit_look

    unit = pick_unit(args.unit)
    status, payload = post_json(f"{lab_url(args.lab_url)}/api/stackchan/unit/{quote(unit)}/dev/look", {})
    if status != 200:
        print(payload.get("error", "The lab host gave no picture. Check that it is running and the robot is connected."), file=sys.stderr)
        return 1
    parts = {}
    for key in ("screen", "camera"):
        item = payload.get(key) or {}
        if "png_b64" in item:
            parts[key] = base64.b64decode(item["png_b64"])
        else:
            print(f"{key}: {item.get('error', 'no picture')}", file=sys.stderr)
    if not parts:
        return 1
    out_dir = Path(args.out_dir or os.environ.get("MAIPAI_LOOK_DIR") or Path.home() / "stackchan-models" / "looks").expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if out_dir == repo or repo in out_dir.parents:
        print("Looks are the household's pictures and are never saved inside the repository. Choose another --out-dir.", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(out_dir, 0o700)
    png = unit_look.side_by_side(parts["screen"], parts["camera"]) if len(parts) == 2 else next(iter(parts.values()))
    path = out_dir / f"look-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.png"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(png)
    note = unit_look.darkness_note(parts["camera"]) if "camera" in parts else ""
    print(f"{path} ({'+'.join(parts)})")
    if note:
        print(note, file=sys.stderr)
    return 0

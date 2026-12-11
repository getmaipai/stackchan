"""The bench scripts' way to reach the robot without the cable (step 26): tool calls, log lines and pictures through the lab host.

Usage as a module: import fw_link; fw_link.tool("self.version.get") -> dict; fw_link.logs(200) -> list of lines; fw_link.memory() -> the memory numbers.
Env: MAIPAI_LINK=1 switches the bench scripts (fw-serial.py, bench-train.py, fw-stress.py, fw-power-run.py) to this path; MAIPAI_LAB_URL (default
http://127.0.0.1:9782; from another machine open a tunnel first, see docs/design/dev-ota.md); MAIPAI_DEV_UNIT (the robot id).
The lab host must run with MAIPAI_DEV_UNIT_TOOLS=1 (scripts/run-host-lab.sh does). Placement: host tooling (development only). Upstream: host/maipai_body/dev_link_cli.py."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
MEMORY_KEYS = ("internal_free", "internal_min", "internal_big", "psram_free", "psram_min", "psram_big", "uptime_s")


def enabled() -> bool:
    return os.environ.get("MAIPAI_LINK") == "1"


def lab_url() -> str:
    return (os.environ.get("MAIPAI_LAB_URL") or "http://127.0.0.1:9782").rstrip("/")


def unit() -> str:
    value = os.environ.get("MAIPAI_DEV_UNIT")
    if not value:
        raise RuntimeError("Say which robot: set MAIPAI_DEV_UNIT to its Device-Id (stackchan units lists them).")
    return value.lower()


def _request(path: str, body: dict | None, timeout: float) -> dict:
    url = f"{lab_url()}/api/stackchan/unit/{quote(unit())}/{path}"
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (the lab address the person set)
            return json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode() or "{}").get("error", "")
        except ValueError:
            detail = ""
        raise RuntimeError(detail or f"The lab host answered HTTP {error.code} for {path}.") from error
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeError(f"The lab host at {lab_url()} did not answer ({error}). Start it with bash scripts/run-host-lab.sh --keep-data, or set MAIPAI_LAB_URL.") from error


def tool(name: str, args: dict | None = None, timeout: float = 60.0) -> dict:
    """One robot tool through the lab host's dev/tool route; the robot's own answer (a dict)."""
    answer = _request("dev/tool", {"name": name, "args": args or {}}, timeout).get("answer")
    return answer if isinstance(answer, dict) else {"result": answer}


def logs(lines: int = 200) -> list[str]:
    answer = _request(f"dev/logs?lines={int(lines)}", None, 60.0)
    return list(answer.get("lines") or [])


def memory() -> dict:
    """The gate numbers from self.version.get (internal free and lowest, largest internal block, PSRAM free and lowest, uptime)."""
    answer = tool("self.version.get", {}, 20.0)
    return {key: answer.get(key) for key in MEMORY_KEYS if answer.get(key) is not None}


def screen_png(path: str) -> None:
    """The screen as a PNG file (the devcapture tools, through dev/look)."""
    import base64

    answer = _request("dev/look", {}, 120.0)
    shot = answer.get("screen") or {}
    if "png_b64" not in shot:
        raise RuntimeError(shot.get("error") or "The robot gave no screen picture. Load the devcapture image with scripts/fw-ship-dev.sh.")
    Path(path).write_bytes(base64.b64decode(shot["png_b64"]))


def needs_cable(script: str, why: str) -> None:
    """Say plainly that a script cannot run over the link and stop."""
    print(f"{script} needs the cable: {why} Plug the robot into the computer that runs it and run it without MAIPAI_LINK=1.", file=sys.stderr)
    raise SystemExit(3)

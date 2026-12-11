"""`stackchan map`: for every area of the robot, its status, how many patches build it and what the robot says right now, in one call.

The areas, their reads and their probes come from the systems manifest (the copy the host ships: static/systems.json, written by
scripts/gen-systems.py). The command reads the bench robot through the lab host and calls only the tools in READ_ONLY: tools that
change nothing. A read the manifest names that is not in READ_ONLY is refused here, whatever the manifest says."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

READ_ONLY = frozenset(
    {"self.version.get", "self.character.status", "self.motion.status", "self.privacy.get", "self.audio.sound_info", "self.system.crash_info"}
)
MANIFEST = Path(__file__).with_name("static") / "systems.json"
Call = Callable[[str], Any]
FAILED = "read_failed"  # the key of a read that did not work; no robot tool answers with it


class MapError(ValueError):
    """A plain sentence for the person running the command."""


def load_areas(path: Path = MANIFEST) -> list[dict[str, Any]]:
    try:
        areas = json.loads(path.read_text()).get("areas")
    except (OSError, ValueError) as error:
        raise MapError(f"The systems manifest {path} could not be read ({type(error).__name__}). Run python3 scripts/gen-systems.py in the repository, then try again.") from error
    if not areas:
        raise MapError(f"The systems manifest {path} has no areas. Run python3 scripts/gen-systems.py in the repository, then try again.")
    return areas


def wanted_tools(areas: list[dict[str, Any]]) -> list[str]:
    """The distinct tools the areas read, the build line first. A tool outside READ_ONLY is an error, never a call."""
    tools = ["self.version.get"]
    for area in areas:
        for item in [*area.get("reads", []), *area.get("probes", [])]:
            tool = str(item.get("tool", ""))
            if tool not in READ_ONLY:
                raise MapError(f"The area {area.get('id')} asks for {tool}, which is not a read-only tool this command may call. Remove it from the manifest's reads.")
            if tool not in tools:
                tools.append(tool)
    return tools


def collect(call: Call, areas: list[dict[str, Any]]) -> dict[str, Any]:
    """One call per tool. An answer is the robot's dict, or {FAILED: sentence} when that read failed (the others still show). A robot answer
    may carry its own `error` field (the face status does, empty when all is well), so a failed read uses a key no tool has."""
    answers: dict[str, Any] = {}
    for tool in wanted_tools(areas):
        try:
            value = call(tool)
        except Exception as error:  # noqa: BLE001 (a robot that dropped off is a plain line)
            value = {FAILED: f"The robot did not answer ({type(error).__name__}). Check that it is connected, then try again."}
        if not isinstance(value, dict):
            value = {FAILED: str(value)[:120] or "The robot gave an empty answer."}
        elif FAILED not in value and value.get("ok") is False and value.get("error"):
            value = {FAILED: str(value["error"])[:120]}
        answers[tool] = value
    return answers


def _short(value: Any) -> str:
    text = json.dumps(value, separators=(",", ":")) if isinstance(value, (dict, list)) else str(value)
    return text if len(text) <= 48 else text[:45] + "..."


def render(areas: list[dict[str, Any]], answers: dict[str, Any], unit: str = "") -> list[str]:
    """The printed map: one build line, then each area with its status, patch count, live fields and probe verdicts."""
    version = answers.get("self.version.get", {})
    if FAILED in version:
        lines = [f"Robot {unit}: {version[FAILED]}".strip()]
    else:
        lines = [
            f"Robot {unit}: build {version.get('fw_build', '?')}, version {version.get('version', '?')}, image {version.get('image_kind', '?')}, "
            f"up {version.get('uptime_s', '?')} s, last restart {version.get('reset_reason', '?')}"
        ]
    for area in areas:
        lines.append(f"{area.get('title', area.get('id'))} [{area.get('status', '?')}] {area.get('patches', 0)} patches, {area.get('unproven', 0)} unproven")
        for read in area.get("reads", []):
            answer = answers.get(read["tool"], {FAILED: "not read"})
            if FAILED in answer:
                lines.append(f"  {read['tool']}: {answer[FAILED]}")
                continue
            shown = [f"{field}={_short(answer[field])}" if field in answer else f"{field}=(not reported)" for field in read.get("fields", [])]
            lines.append(f"  {read['tool']}: " + " ".join(shown))
        for probe in area.get("probes", []):
            answer = answers.get(probe["tool"], {})
            if FAILED in answer or not answer:
                verdict = "unknown (the read failed)"
            else:
                verdict = "in this image" if probe["field"] in answer else "NOT in this image"
            lines.append(f"  patch {probe['patch']}: {verdict} (field {probe['field']} of {probe['tool']})")
    return lines


def run_map(args: Any) -> int:
    """`stackchan map [--unit ID] [--lab-url URL] [--json]`."""
    from maipai_body.dev_link_cli import lab_url, pick_unit, post_json

    try:
        areas = load_areas()
        unit = pick_unit(args.unit)
        base = f"{lab_url(args.lab_url)}/api/stackchan/unit/{quote(unit)}/dev/tool"
        first_error: list[str] = []

        def call(tool: str) -> Any:
            status, payload = post_json(base, {"name": tool, "args": {}}, timeout=30.0)
            if status != 200:
                message = str(payload.get("error") or f"The lab host answered HTTP {status}.")
                first_error.append(message)
                return {FAILED: message}
            return payload.get("answer")

        answers = collect(call, areas)
    except MapError as error:
        print(str(error), file=sys.stderr)
        return 1
    if getattr(args, "json", False):
        print(json.dumps({"unit": unit, "answers": answers, "areas": areas}, indent=1))
    else:
        print("\n".join(render(areas, answers, unit)))
    return 1 if len(first_error) == len(answers) else 0

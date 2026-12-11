#!/usr/bin/env python3
"""Generate the systems pages from the manifest, so docs, diagram, coverage table and playground cannot drift.

Usage: gen-systems.py [--check]   (no flag: write the files; --check: fail when a file differs or the manifest is invalid)

Reads docs/design/foundation/systems.json (schema maipai.systems/1). Writes:
  docs/dev/systems/index.md             the 24 systems in order, with the per-system test coverage table
  docs/dev/systems/<id>.md              one page per system
  docs/design/foundation/systems-diagram.mmd   the layer and system diagram
  host/maipai_body/static/systems.json  the slim copy the playground Systems page reads
The schema check below is a small local copy. When the vendored maipai.systems/1 snapshot lands, set SCHEMA to its path.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs/design/foundation/systems.json"
SCHEMA = ROOT / "docs/design/foundation/systems.schema.local.json"
BASELINE = ROOT / "docs/design/foundation/systems-unplaced.json"   # tools and switches with no owner yet; may only shrink
BODY = "stackchan"


def load() -> dict:
    data = json.loads(MANIFEST.read_text())
    errors = validate(data, json.loads(SCHEMA.read_text()))
    if errors:
        sys.exit("systems manifest invalid:\n  " + "\n  ".join(errors) + "\nFix the manifest and run scripts/gen-systems.py again.")
    return data


def validate(data: dict, schema: dict) -> list[str]:
    """The small local schema: required keys, known layers and bodies, unique ids, tests that exist."""
    errors: list[str] = []
    for key in schema["top_required"]:
        if key not in data:
            errors.append(f"missing top-level key {key}")
    if data.get("schema") != schema["id"]:
        errors.append(f"schema is {data.get('schema')!r}, expected {schema['id']!r}")
    if errors:
        return errors
    layers = {layer["n"] for layer in data["layers"]}
    bodies = {b["id"] for b in data["bodies"]}
    seen: set[str] = set()
    for s in data["systems"]:
        sid = s.get("id", "?")
        for key in schema["system_required"]:
            if key not in s:
                errors.append(f"system {sid}: missing {key}")
        if sid in seen:
            errors.append(f"system {sid}: duplicate id")
        seen.add(sid)
        if s.get("layer") not in layers:
            errors.append(f"system {sid}: unknown layer {s.get('layer')}")
        for c in s.get("components", []):
            if not c["id"].startswith(sid + "."):
                errors.append(f"component {c['id']}: id must start with {sid}.")
            for key in schema["component_required"]:
                if key not in c:
                    errors.append(f"component {c['id']}: missing {key}")
            if c.get("type") not in schema["component_types"]:
                errors.append(f"component {c['id']}: unknown type {c.get('type')}")
            for body in c.get("status", {}):
                if body not in bodies:
                    errors.append(f"component {c['id']}: unknown body {body}")
            for t in c.get("tests", []):
                if not (ROOT / t).exists():
                    errors.append(f"component {c['id']}: test file {t} does not exist")
    owners: dict[str, str] = {}
    toolown: dict[str, str] = {}
    for s in data["systems"]:
        for c in s.get("components", []):
            for key in c.get("owns", []):
                if key in owners:
                    errors.append(f"state {key}: owned by both {owners[key]} and {c['id']}; one owner only")
                owners[key] = c["id"]
            for t in c.get("tools", []):
                if t in toolown:
                    errors.append(f"tool {t}: listed by both {toolown[t]} and {c['id']}; one owner only")
                toolown[t] = c["id"]
    # Events: declared once; every listened event is declared somewhere.
    declared: dict[str, str] = {}
    for s in data["systems"]:
        for c in s.get("components", []):
            for e in c.get("events", []):
                if e in declared:
                    errors.append(f"event {e}: declared by both {declared[e]} and {c['id']}; one owner only")
                declared[e] = c["id"]
    for s in data["systems"]:
        for c in s.get("components", []):
            for e in c.get("listens", []):
                if e not in declared:
                    errors.append(f"component {c['id']} listens to event {e}, which no component declares; declare it or fix the name")
    # Kconfig switches: a switch is named by one system; a switch in firmware that no system names is listed, and may not grow.
    sw: dict[str, str] = {}
    for s in data["systems"]:
        for key in [s.get("switch"), *s.get("switches", [])] + [k for c in s.get("components", []) for k in [c.get("switch"), *c.get("switches", [])]]:
            if key and key != "none" and not re.match(r"CONFIG_MAIPAI_L\d_", key):   # layer switches are shared by design
                if key in sw and sw[key] != s["id"]:
                    errors.append(f"switch {key}: named by both systems {sw[key]} and {s['id']}; one system only")
                sw[key] = s["id"]
    base = json.loads(BASELINE.read_text()) if BASELINE.exists() else {"tools": [], "switches": []}
    for t in set(unplaced_tools(data)) - set(base["tools"]):
        errors.append(f"tool {t} is in schema/tools.json but no component lists it; add it to a component (or, if it truly has no owner yet, run gen-systems.py --accept-unplaced)")
    for k in set(unplaced_switches(data)) - set(base["switches"]):
        errors.append(f"switch {k} is in firmware but no system names it; add it to a system or component (or run gen-systems.py --accept-unplaced)")
    return errors


def unplaced_switches(data: dict) -> list[str]:
    """MAIPAI_ Kconfig switches defined in firmware/ that no system or component names."""
    found = set()
    for path in (ROOT / "firmware").rglob("*"):
        if path.is_file() and path.suffix in {".patch", ".txt", ""} and path.name.startswith(("Kconfig", "SF", "UX", "UI")) or path.suffix == ".patch":
            try:
                found |= set(re.findall(r"^\+?config (MAIPAI_[A-Z0-9_]+)", path.read_text(errors="ignore"), re.M))
            except OSError:
                pass
    named = {k for s in data["systems"] for k in [s.get("switch"), *s.get("switches", [])]} | {k for s in data["systems"] for c in s.get("components", []) for k in [c.get("switch"), *c.get("switches", [])]}
    return sorted(f"CONFIG_{k}" if not k.startswith("CONFIG_") else k for k in found if (k if k.startswith("CONFIG_") else "CONFIG_" + k) not in named)


def unplaced_tools(data: dict) -> list[str]:
    """Firmware tools in schema/tools.json that no component lists."""
    tools = json.loads((ROOT / "schema/tools.json").read_text())["tools"]
    taken = {t for s in data["systems"] for c in s.get("components", []) for t in c.get("tools", [])}
    return sorted(set(tools) - taken)


def comp_status(c: dict) -> str:
    return c.get("status", {}).get(BODY, "unset")


def sys_status(s: dict) -> str:
    """The system's state on this body: its own status, else the weakest component, else 'index row'."""
    if "status" in s:
        return s["status"].get(BODY, "unset")
    comps = s.get("components", [])
    if not comps:
        return "index row"
    order = ["built", "designed", "reserved", "absent", "unset"]
    return max((comp_status(c) for c in comps), key=lambda x: order.index(x) if x in order else 9)


def coverage(s: dict) -> tuple[int, int]:
    comps = [c for c in s.get("components", []) if comp_status(c) == "built"]
    return sum(1 for c in comps if c.get("tests")), len(comps)


def budget_line(b: dict | None) -> str:
    if not b or b.get("basis") == "unset":
        return "not measured yet"
    parts = [f"{k.replace('_kb', '')} {v} KB" if k.endswith("_kb") else f"cpu {v}%" for k, v in b.items() if k != "basis" and v is not None]
    return ", ".join(parts) + f" ({b.get('basis')})"


def link(path: str, depth: int) -> str:
    return f"[{path}]({'../' * depth}{path})" if False else f"`{path}`"


def page(data: dict, s: dict) -> str:
    layer = next(layer for layer in data["layers"] if layer["n"] == s["layer"])
    out = [f"# {s['title']}", "", f"System `{s['id']}`, layer {layer['n']} ({layer['title']}). Owner: {s['owner']}. State on StackChan: {sys_status(s)}.", ""]
    if s.get("purpose"):
        out += [s["purpose"], ""]
    if not s.get("components"):
        out += ["This system is an index row. Its components, switch and budget are not written down yet; they are added to the manifest when the system is built. The playground says so on its Systems page.", ""]
        if s.get("parts"):
            out += ["Firmware parts it covers: " + ", ".join(f"`{p}`" for p in s["parts"]) + ".", ""]
        return "\n".join(out) + "\n"
    out += ["| Setting | Value |", "|---|---|", f"| Switch | `{s.get('switch', 'none')}` |", f"| Loads | {s.get('load', 'unset')} |", f"| Memory and CPU budget | {budget_line(s.get('budget'))} |", f"| Capabilities | {', '.join(s.get('capabilities', [])) or 'none'} |", ""]
    if s.get("never"):
        out += ["Never:", ""] + [f"- {n}" for n in s["never"]] + [""]
    out += ["## Components", "", "| Component | Type | State | Tools | Events | Tests |", "|---|---|---|---|---|---|"]
    for c in s["components"]:
        tools = ", ".join(f"`{t}`" for t in c.get("tools", [])) or "none"
        ev = ", ".join(f"`{e}`" for e in c.get("events", [])) or "none"
        tests = ", ".join(f"`{t}`" for t in c.get("tests", [])) or "none yet"
        out.append(f"| {c['title']} (`{c['id']}`) | {c['type']} | {comp_status(c)} | {tools} | {ev} | {tests} |")
    out.append("")
    draws = [c for c in s["components"] if c.get("draws")]
    if draws:  # a component that puts something on the screen says what, so "what draws X" has one answer
        out += ["## What draws what", "", "| Component | Draws |", "|---|---|"]
        out += [f"| `{c['id']}` | {'; '.join(c['draws'])} |" for c in draws] + [""]
    if s.get("docs"):
        out += ["Design notes: " + ", ".join(f"`{d}`" for d in s["docs"]) + ".", ""]
    return "\n".join(out) + "\n"


def index(data: dict) -> str:
    out = ["# Systems", "", "Generated from `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. The playground Systems page, the diagram and the test plan use this same list and order.", ""]
    out += ["| # | System | Layer | State | Components | Built with tests | Test files |", "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(data["systems"], 1):
        with_t, built = coverage(s)
        files = sorted({t for c in s.get("components", []) for t in c.get("tests", [])})
        cov = f"{with_t} of {built}" if built else "none built"
        out.append(f"| {i} | [{s['title']}]({s['id']}.md) | {s['layer']} | {sys_status(s)} | {len(s.get('components', []))} | {cov} | {len(files)} |")
    out += ["", "A system marked `index row` has no components in the manifest yet, so its test coverage reads `none built`. That is a gap to close, not a pass.", ""]
    return "\n".join(out) + "\n"


def diagram(data: dict) -> str:
    out = ["flowchart TB"]
    for layer in data["layers"]:
        members = [s for s in data["systems"] if s["layer"] == layer["n"]]
        if not members:
            continue
        out.append(f'  subgraph L{layer["n"]}["L{layer["n"]} {layer["title"]}"]')
        out.append("    direction LR")
        for s in members:
            out.append(f'    {s["id"]}["{s["title"]}<br/>{sys_status(s)}"]')
        out.append("  end")
    return "\n".join(out) + "\n"


def unassigned(data: dict) -> str:
    out = ["# Unassigned findings", "", "Generated from `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. Each row is a piece of the robot that no system owns yet. Nothing here was guessed into a system: the owner decides, then the row moves into a component.", ""]
    rows = data.get("unassigned", [])
    out += ["## Listed in the manifest", ""]
    if rows:
        out += ["| What | Where | Why it is not placed |", "|---|---|---|"] + [f"| {r['what']} | `{r['path']}` | {r['why']} |" for r in rows]
    else:
        out.append("None.")
    tools = unplaced_tools(data)
    out += ["", f"## Firmware tools no component lists ({len(tools)})", ""]
    out += [f"- `{t}`" for t in tools] if tools else ["None."]
    sw = unplaced_switches(data)
    out += ["", f"## Firmware switches no system names ({len(sw)})", ""]
    out += [f"- `{k}`" for k in sw] if sw else ["None."]
    return "\n".join(out) + "\n"


def questions(data: dict) -> str:
    out = ["# Unassigned components: questions for the owner", "", "Generated from the `questions` list in `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. Each line is a tool or build switch whose owner the code does not make clear. Answer one line, then move the item into a component in the manifest; the drift check keeps this list from growing.", ""]
    groups: dict[str, list[dict]] = {}
    for q in data.get("questions", []):
        groups.setdefault((q.get("candidates") or ["none"])[0], []).append(q)
    titles = {s["id"]: s["title"] for s in data["systems"]}
    for sid in sorted(groups):
        out += [f"## Candidate owner: {titles.get(sid, sid)} (`{sid}`)", ""]
        for q in groups[sid]:
            others = [c for c in q.get("candidates", [])[1:]]
            alt = f" (or: {', '.join(others)})" if others else ""
            out.append(f"- `{q['item']}`{alt}: {q['question']}")
        out.append("")
    return "\n".join(out) + "\n"


def slim(data: dict) -> str:
    rows = []
    for s in data["systems"]:
        rows.append(
            {
                "id": s["id"],
                "title": s["title"],
                "layer": s["layer"],
                "state": sys_status(s),
                "purpose": s.get("purpose", ""),
                "switch": s.get("switch", ""),
                "load": s.get("load", ""),
                "budget": budget_line(s.get("budget")),
                "coverage": {"tested": coverage(s)[0], "built": coverage(s)[1]},
                "components": [{"id": c["id"], "title": c["title"], "state": comp_status(c), "tools": c.get("tools", []), "events": c.get("events", []), "tests": c.get("tests", [])} for c in s.get("components", [])],
            }
        )
    # The areas of the how-it-works map, cut down to what `stackchan map` prints (host/maipai_body/unit_map.py): no prose, no file lists.
    areas = [
        {"id": a["id"], "title": a["title"], "status": a["status"], "patches": len(a.get("patches", [])), "unproven": len(a.get("unproven", [])), "reads": a.get("reads", []), "probes": a.get("probes", [])}
        for a in data.get("areas", [])
    ]
    return json.dumps({"layers": data["layers"], "systems": rows, "areas": areas}, indent=1) + "\n"


def outputs(data: dict) -> dict[Path, str]:
    files: dict[Path, str] = {
        ROOT / "docs/dev/systems/index.md": index(data),
        ROOT / "docs/dev/systems/unassigned.md": unassigned(data),
        ROOT / "docs/dev/unassigned-components.md": questions(data),
        ROOT / "docs/design/foundation/systems-diagram.mmd": diagram(data),
        ROOT / "host/maipai_body/static/systems.json": slim(data),
    }
    for s in data["systems"]:
        files[ROOT / f"docs/dev/systems/{s['id']}.md"] = page(data, s)
    return files


def main() -> int:
    check = "--check" in sys.argv
    if "--accept-unplaced" in sys.argv:
        raw = json.loads(MANIFEST.read_text())
        BASELINE.write_text(json.dumps({"tools": unplaced_tools(raw), "switches": unplaced_switches(raw)}, indent=1) + "\n")
        print("systems: wrote the unplaced baseline; it may only shrink from here")
    data = load()
    files = outputs(data)
    stale = []
    for path, text in files.items():
        if not path.exists() or path.read_text() != text:
            stale.append(path.relative_to(ROOT).as_posix())
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
    gen_dir = ROOT / "docs/dev/systems"
    extra = [p.name for p in gen_dir.glob("*.md") if ROOT / "docs/dev/systems" / p.name not in files] if gen_dir.exists() else []
    if check:
        if stale or extra:
            print("systems: FAIL out of date: " + ", ".join(stale + extra) + ". Run python3 scripts/gen-systems.py and commit the result.")
            return 1
        print(f"systems: ok ({len(data['systems'])} systems)")
        return 0
    for name in extra:
        (gen_dir / name).unlink()
    print(f"systems: wrote {len(files)} files, {len(stale)} changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

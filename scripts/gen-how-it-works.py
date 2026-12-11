#!/usr/bin/env python3
"""Intent: build the "how it works" map (docs/design/foundation/00-how-it-works.md and one page per area) from the systems manifest
and from facts read out of the code, so the map cannot go stale. Hand-written text lives only in the `areas` and `how_it_works`
parts of docs/design/foundation/systems.json. Read from the code on every run: firmware/patches/ORDER with each patch's files and
switches, the unit tools (schema/tools.json), the diag checks the patches register, the settings keys, the face recipes and part
ids, and the build kinds.
Usage: python3 scripts/gen-how-it-works.py            write the pages (scripts/repo-map.py runs this, so the pre-commit hook does too)
       python3 scripts/gen-how-it-works.py --check    exit 1 with one line per problem: a page differs from a fresh run, a patch, tool or
                                                      settings key has no owning area, or the map names a file, tool or owner that is gone
       python3 scripts/gen-how-it-works.py --tree DIR also check every `fw:` path and line number against a replayed firmware tree
Placement: repo tooling (docs). Upstream: none."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs/design/foundation/systems.json"
INDEX = ROOT / "docs/design/foundation/00-how-it-works.md"
PAGES = ROOT / "docs/design/foundation/how-it-works"
PATCHES = ROOT / "firmware/patches"
BANNED = re.compile(r"\b(probably|most likely|presumably)\b", re.IGNORECASE)
REPO_PATH = re.compile(r"`((?:host|scripts|docs|firmware|schema)/[^`\s:<>*]+)(?![^`\s:]*[<*])")  # a path with a <placeholder> or a * is a pattern, not a file
FW_PATH = re.compile(r"`fw:([^`\s:]+)(?::(\d+))?")
STATUS = ("shipped", "partial", "design")
HEAD = "Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`."


def patch_id(name: str) -> str:
    return name.split("-", 1)[0]


def read_patches() -> list[dict]:
    """Every row of ORDER in apply order: id, file stem, the files it touches, the switches its Kconfig line names, the diag checks it adds."""
    rows = []
    for row in (r.strip() for r in (PATCHES / "ORDER").read_text().splitlines()):
        if not row or row.startswith("#"):
            continue
        text = (PATCHES / row).read_text(errors="replace") if (PATCHES / row).is_file() else ""
        rows.append(
            {
                "id": patch_id(row),
                "stem": row[: -len(".patch")] if row.endswith(".patch") else row,
                "files": sorted(set(re.findall(r"^\+\+\+ b/(\S+)", text, re.MULTILINE))),
                "switches_added": re.findall(r"^\+\s*config (MAIPAI_[A-Z0-9_]+)", text, re.MULTILINE),
                "switches_removed": re.findall(r"^-\s*config (MAIPAI_[A-Z0-9_]+)", text, re.MULTILINE),
                "checks_added": re.findall(r'^\+\s*mdg_add\(&\w+, "(\w+)", "(\w+)"', text, re.MULTILINE),
                "checks_removed": re.findall(r'^-\s*mdg_add\(&\w+, "(\w+)", "(\w+)"', text, re.MULTILINE),
                "live_ids": dict(re.findall(r"^\+#define (MKF_LIVE_(?:EYES|MOUTH)_ID) (\d+)", text, re.MULTILINE)),
            }
        )
    return rows


def _settings_keys_path() -> Path:
    """The shared settings_keys.py, in the host's virtualenv (the package moved to maipai-bot-host 0.11.0)."""
    found = sorted((ROOT / "host/.venv").glob("lib/python*/site-packages/maipai_bot_host/settings_keys.py"))
    if not found:
        raise SystemExit("maipai-bot-host is not installed. Run `cd host && uv sync` and try again.")
    return found[0]


def read_facts() -> dict:
    patches = read_patches()
    tools = json.loads((ROOT / "schema/tools.json").read_text())["tools"]
    keys = re.findall(r'^[A-Z_]+_KEY\s*=\s*"([^"]+)"', _settings_keys_path().read_text(), re.MULTILINE)
    kit = json.loads((ROOT / "host/maipai_body/face_kit_recipes.json").read_text())
    checks: list[tuple[str, str, str]] = []
    live: dict[str, str] = {}
    switches: dict[str, str] = {}  # the switch and the patch that added it; a switch a later patch removes is gone
    for p in patches:
        for name in p["switches_removed"]:
            switches.pop(name, None)
        for name in p["switches_added"]:
            switches.setdefault(name, p["id"])
        for system, name in p["checks_removed"]:
            checks = [c for c in checks if (c[0], c[1]) != (system, name)]
        checks += [(system, name, p["id"]) for system, name in p["checks_added"]]
        live.update(p["live_ids"])
    return {
        "patches": patches,
        "tools": {name: patch_id(patch) for name, patch in sorted(tools.items())},
        "settings": keys,
        "recipes": kit["recipes"] + kit["calm"],
        "default_recipe": kit["recommended_default"],
        "diag_checks": checks,
        "switches": switches,
        "live_ids": live,
        "kinds": sorted(p.name.split(".", 1)[1].rsplit(".defaults", 1)[0] for p in (ROOT / "firmware/configs").glob("sdkconfig.*.defaults")),
    }


def owners(areas: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for a in areas:
        for pid in a.get("patches", []):
            out.setdefault(pid, []).append(a["id"])
    return out


def key_area(areas: list[dict], key: str) -> list[str]:
    return [a["id"] for a in areas if any(key.startswith(prefix) for prefix in a.get("settings", []))]


def problems(data: dict, facts: dict, tree: Path | None) -> list[str]:
    """The drift gates. Each line says what is wrong and what to do."""
    out: list[str] = []
    areas = data.get("areas", [])
    hiw = data.get("how_it_works", {})
    comps = {c["id"] for s in data["systems"] for c in s.get("components", [])}
    systems = {s["id"] for s in data["systems"]}
    known = list(dict.fromkeys(p["id"] for p in facts["patches"]))  # three old ids (003, 099, M01) name two patches each; one owner covers both
    touched = {f for p in facts["patches"] for f in p["files"]}
    own = owners(areas)
    fix = "in the `areas` list of docs/design/foundation/systems.json, then run bash scripts/repo-map.sh"
    unowned = [pid for pid in known if pid not in own]
    if unowned:
        out.append(f"{len(unowned)} patch(es) of firmware/patches/ORDER have no owning area: {', '.join(unowned[:12])}{' and more' if len(unowned) > 12 else ''}. Add each id to the `patches` of its area {fix}; change the area's notes or pieces when the patch changes how the area works.")
    for pid, where in own.items():
        if pid not in known:
            out.append(f"area {where[0]} lists patch {pid}, which is not in firmware/patches/ORDER. Remove it or fix the id {fix}.")
        if len(where) > 1:
            out.append(f"patch {pid} is listed by {' and '.join(where)}. Keep it in the one area that owns it {fix}.")
    base_tools = [t for a in areas for t in a.get("base_tools", [])]
    for tool, pid in facts["tools"].items():
        if pid not in own and base_tools.count(tool) != 1:
            out.append(f"tool {tool} ({pid}) has {base_tools.count(tool)} owning areas. A tool of a patch follows its patch; a base firmware tool goes in the `base_tools` of exactly one area {fix}.")
    for tool in base_tools:
        if tool not in facts["tools"]:
            out.append(f"base tool {tool} is not in schema/tools.json any more. Remove it from `base_tools` {fix}.")
    for key in facts["settings"]:
        where = key_area(areas, key)
        if len(where) != 1:
            out.append(f"settings key {key} (maipai_bot_host/settings_keys.py) is claimed by {len(where)} areas ({', '.join(where) or 'none'}). Put its prefix in the `settings` of exactly one area {fix}.")
    read_ok = set(hiw.get("read_tools", []))
    for tool in read_ok:
        if tool not in facts["tools"]:
            out.append(f"read tool {tool} is not in schema/tools.json any more. Remove it from `how_it_works.read_tools` {fix}.")
    for a in areas:
        aid = a["id"]
        if a.get("status") not in STATUS:
            out.append(f"area {aid}: status {a.get('status')!r} is not one of {', '.join(STATUS)}. Fix it {fix}.")
        for s in a.get("systems", []):
            if s not in systems:
                out.append(f"area {aid} names system {s}, which the manifest does not have. Fix the name {fix}.")
        text = json.dumps(a)
        word = BANNED.search(text)
        if word:
            out.append(f'area {aid} says "{word.group(0)}". Write the fact, or put it in `unproven` with the one check that decides it.')
        for piece in a.get("pieces", []):
            for owner in re.findall(r"`([a-z][a-z0-9]*\.[a-z][a-z0-9_]*)`", piece.get("owner", "")):
                if owner not in comps:
                    out.append(f"area {aid}: piece owner {owner} is not a component of the manifest. Use a component id that exists, or add the component.")
            cell = piece.get("files", "") + " " + piece.get("proof", "")
            for path in REPO_PATH.findall(cell):
                if not (ROOT / path.rstrip(".,;)")).exists():
                    out.append(f"area {aid}: {path} does not exist any more. Point the piece at the file that holds the fact now.")
            for rel, line in FW_PATH.findall(cell):
                if f"firmware/{rel}" not in touched and rel not in hiw.get("base_files", []):
                    out.append(f"area {aid}: fw:{rel} is touched by no patch of ORDER and is not in `how_it_works.base_files`. Fix the path, or add a stock file to that list after checking it in a replayed tree.")
                if tree is not None:
                    target = tree / "firmware" / rel
                    if not target.exists():
                        out.append(f"area {aid}: fw:{rel} is not in the tree {tree}. Fix the path.")
                    elif line and target.is_file() and int(line) > len(target.read_text(errors="replace").splitlines()):
                        out.append(f"area {aid}: fw:{rel}:{line} is past the end of the file in {tree}. Find the line again.")
        for read in a.get("reads", []):
            if read["tool"] not in read_ok:
                out.append(f"area {aid} reads {read['tool']}, which is not in `how_it_works.read_tools`. Only tools that change nothing may be read; add it there after reading its code, or remove the read.")
        for probe in a.get("probes", []):
            if probe["patch"] not in known or probe["tool"] not in read_ok:
                out.append(f"area {aid}: probe {probe['tool']}.{probe['field']} names a patch or tool that is gone. Fix or remove it.")
    return out


def cap(items: list[str], n: int) -> str:
    return ", ".join(items[:n]) + (f" and {len(items) - n} more" if len(items) > n else "")


def area_page(data: dict, facts: dict, a: dict) -> str:
    mine = [p for p in facts["patches"] if p["id"] in set(a.get("patches", []))]
    ids = {p["id"] for p in mine}
    out = [f"# How it works: {a['title']}", "", HEAD, "", f"Area: `{a['id']}`. Systems: {', '.join(f'`{s}`' for s in a['systems']) or 'none'}. Status: {a['status']}. {a.get('checked', '')}".rstrip(), "", a["notes"], ""]
    out += ["| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |", "|---|---|---|---|---|"]
    out += [f"| {p['piece']} | {p['owner']} | {p['files']} | {p['status']} | {p['proof']} |" for p in a.get("pieces", [])] + [""]
    for more in a.get("more", []):
        out += ([f"## {more['title']}", ""] if more.get("title") else []) + [more["text"], ""]
    out += ["## Known gaps", ""] + [f"- {g}" for g in a.get("gaps", [])] + [""]
    out += ["## Unproven", ""] + ([f"- {u}" for u in a["unproven"]] if a.get("unproven") else ["Nothing: every row above was read in the code."]) + [""]
    if a.get("reads") or a.get("probes"):
        out += ["## Read it live", "", "`stackchan map` prints these from the robot in one call (read-only tools only).", ""]
        out += [f"- `{r['tool']}`: {', '.join(f'`{f}`' for f in r['fields'])}" for r in a.get("reads", [])]
        out += [f"- The field `{p['field']}` of `{p['tool']}` exists only when patch {p['patch']} is in the image." for p in a.get("probes", [])] + [""]
    out += ["## From the code", "", "Everything below is read from the code on each run."]
    tools = sorted({t for t, pid in facts["tools"].items() if pid in ids} | set(a.get("base_tools", [])))
    out += ["", f"Unit tools ({len(tools)}): " + (", ".join(f"`{t}`" for t in tools) if tools else "none") + "."]
    switches = sorted("CONFIG_" + name for name, pid in facts["switches"].items() if pid in ids)
    out += ["", f"Build switches its patches add ({len(switches)}): " + (", ".join(f"`{s}`" for s in switches) if switches else "none") + "."]
    keys = [k for k in facts["settings"] if any(k.startswith(prefix) for prefix in a.get("settings", []))]
    if a.get("settings"):
        out += ["", f"Settings keys ({len(keys)}): " + (", ".join(f"`{k}`" for k in keys) or "none") + "."]
    for fact in a.get("facts", []):
        out += [""] + fact_lines(facts, fact)
    files = Counter(f for p in mine for f in p["files"])
    top = [f"`{name}` ({n})" for name, n in sorted(files.items(), key=lambda kv: (-kv[1], kv[0]))]
    out += ["", f"Firmware files its patches touch ({len(files)}; the number is how many patches): " + (cap(top, 20) if top else "none") + "."]
    out += ["", "## Patches", "", f"{len(mine)} of {len(facts['patches'])} patches in apply order." if mine else "none", ""]
    if mine:
        out += ["| Patch | File name | Touches |", "|---|---|---|"]
        out += [f"| patch `{p['id']}` | {p['stem']} | {cap([Path(f).name for f in p['files']], 4)} |" for p in mine] + [""]
    return "\n".join(out).rstrip("\n") + "\n"


def fact_lines(facts: dict, fact: str) -> list[str]:
    if fact == "diag_checks":
        return [f"Self-checks the patches register ({len(facts['diag_checks'])}): " + ", ".join(f"`{s}.{n}` ({pid})" for s, n, pid in facts["diag_checks"]) + "."]
    if fact == "kinds":
        return [f"Build kinds ({len(facts['kinds'])}, one `firmware/configs/sdkconfig.<kind>.defaults` each): " + ", ".join(f"`{k}`" for k in facts["kinds"]) + "."]
    if fact == "recipes":
        recipes = facts["recipes"]
        eyes = Counter(r["ids"][0] for r in recipes)
        live_e, live_m = int(facts["live_ids"].get("MKF_LIVE_EYES_ID", -1)), int(facts["live_ids"].get("MKF_LIVE_MOUTH_ID", -1))
        live = [r["name"] for r in recipes if r["ids"][0] == live_e and r["ids"][2] == live_m]
        half = [r["name"] for r in recipes if (r["ids"][0] == live_e) != (r["ids"][2] == live_m)]
        kinds = Counter(r.get("kind", "?") for r in recipes)
        shared = sum(n for n in eyes.values() if n > 1)
        return [
            f"Face recipes ({len(recipes)} in `host/maipai_body/face_kit_recipes.json`: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) + f"). Default: `{facts['default_recipe']}`.",
            "",
            f"Eye parts in use: {len(eyes)}. Recipes that share their eye part with another recipe: {shared}. Eye part ids and how many recipes use each: " + ", ".join(f"{e} ({n})" for e, n in sorted(eyes.items())) + ".",
            "",
            f"Live path: eyes part {live_e} with mouth part {live_m} (read from the patches). Recipes drawn live: " + (", ".join(f"`{n}`" for n in live) or "none") + ". Recipes with only one of the two live parts (they fall to sprites): " + (", ".join(f"`{n}`" for n in half) or "none") + ".",
        ]
    return [f"(unknown fact {fact})"]


def index_page(data: dict, facts: dict, found: list[str]) -> str:
    hiw = data.get("how_it_works", {})
    areas = data.get("areas", [])
    own = owners(areas)
    out = ["# How the robot works: the map", "", HEAD, "", hiw.get("intro", ""), ""]
    out += [f"{i}. {rule}" for i, rule in enumerate(hiw.get("rules", []), 1)] + [""]
    out += ["## Areas", "", "| Area | What it answers | Status | Patches | Unit tools | Unproven |", "|---|---|---|---|---|---|"]
    for a in areas:
        ids = set(a.get("patches", []))
        n_patches = sum(1 for p in facts["patches"] if p["id"] in ids)
        n_tools = sum(1 for pid in facts["tools"].values() if pid in ids) + len(a.get("base_tools", []))
        out.append(f"| [{a['title']}](how-it-works/{a['id']}.md) | {a.get('answers', '')} | {a['status']} | {n_patches} | {n_tools} | {len(a.get('unproven', []))} |")
    total = len(facts["patches"])
    unowned = [p["stem"] for p in facts["patches"] if p["id"] not in own]
    out += ["", f"Counted from the code: {total} patches in `firmware/patches/ORDER`, {len(facts['tools'])} unit tools, {len(facts['diag_checks'])} self-checks, {len(facts['switches'])} build switches, {len(facts['settings'])} settings keys, {len(facts['recipes'])} face recipes, {len(facts['kinds'])} build kinds.", ""]
    out += ["Status words: `shipped` is in the final firmware tree or the host and reachable in the shipped image. `partial` is built with a named piece missing or off. `design` is docs only.", ""]
    if unowned:
        out += ["## Patches with no owning area", "", "These landed without an area. `bash scripts/check.sh` fails until each is added to one area in the manifest.", ""] + [f"- {s}" for s in unowned] + [""]
    out += ["## How to read the robot without changing it", "", hiw.get("read_intro", ""), "", "```", "stackchan map", "```", ""]
    out += ["It calls only these tools, which change nothing: " + ", ".join(f"`{t}`" for t in hiw.get("read_tools", [])) + ".", "", hiw.get("read_warning", ""), ""]
    if hiw.get("measured"):
        out += [f"## Measured on the bench robot, {hiw.get('measured_on', '')}", "", "| Read | Answer |", "|---|---|"] + [f"| {m['read']} | {m['answer']} |" for m in hiw["measured"]] + ["", hiw.get("measured_note", ""), ""]
    if hiw.get("wrong_docs"):
        out += ["## Earlier docs this map found wrong", ""] + [f"- {w}" for w in hiw["wrong_docs"]] + [""]
    out += ["## Keeping it true", ""] + [f"- {k}" for k in hiw.get("keeping", [])] + [""]
    return "\n".join(out).rstrip("\n") + "\n"


def build(data: dict, facts: dict, found: list[str]) -> dict[Path, str]:
    files = {INDEX: index_page(data, facts, found)}
    for a in data.get("areas", []):
        files[PAGES / f"{a['id']}.md"] = area_page(data, facts, a)
    return files


def main(argv: list[str]) -> int:
    data = json.loads(MANIFEST.read_text())
    facts = read_facts()
    tree = Path(argv[argv.index("--tree") + 1]) if "--tree" in argv else None
    found = problems(data, facts, tree)
    files = build(data, facts, found)
    check = "--check" in argv
    stale = []
    for path, text in files.items():
        if not path.is_file() or path.read_text() != text:
            stale.append(path.relative_to(ROOT).as_posix())
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
    extra = sorted(p.relative_to(ROOT).as_posix() for p in PAGES.glob("*.md") if p not in files)
    if not check:
        for name in extra:
            (ROOT / name).unlink()
        if found:  # a write run still says what the gate will refuse, without failing the hook that called it
            print(f"how-it-works: wrote {len(stale)} page(s); {len(found)} problem(s) the check will refuse. Run: python3 scripts/gen-how-it-works.py --check")
        return 0
    if stale or extra:
        found.append(f"{len(stale) + len(extra)} page(s) differ from a fresh run: {', '.join((stale + extra)[:6])}. Run: bash scripts/repo-map.sh, and commit the pages.")
    for line in found:
        print("how-it-works: " + line)
    if not found:
        print(f"how-it-works: ok, {len(facts['patches'])} patches and {len(facts['tools'])} tools owned by {len(data.get('areas', []))} areas")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

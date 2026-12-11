"""The unsigned store call (firmware patches SF198 and SF201): the symbols maipai_assets_put_image and mas_store_image appear only in the asset store files and in
maipai_basekit.cc, never in a tool registration, a websocket handler, the update code or anything that handles host messages, and the call sits in a function
that only the boot path reaches. Read from the added lines of every patch in firmware/patches (the replayed tree is these lines on top of the upstream tree, which
has neither symbol), so a patch that is not in ORDER yet is checked too."""
from __future__ import annotations

import re
from pathlib import Path

PATCHES = Path(__file__).resolve().parents[2] / "firmware" / "patches"
SYMBOLS = ("maipai_assets_put_image", "mas_store_image")
ALLOWED = {"maipai_assets.cc", "maipai_assets.h", "maipai_assets_core.h", "maipai_basekit.cc"}


def _added() -> dict[str, list[tuple[str, str]]]:
    """file path -> [(patch name, added line)] over every patch."""
    out: dict[str, list[tuple[str, str]]] = {}
    for patch in sorted(PATCHES.glob("*.patch")):
        path = None
        for line in patch.read_text().splitlines():
            if line.startswith("+++ "):
                path = line[4:].removeprefix("b/")
            elif line.startswith("diff --git") or line.startswith("--- "):
                continue
            elif path and line.startswith("+"):
                out.setdefault(path, []).append((patch.name, line[1:]))
    return out


def test_symbols_occur_only_in_the_allowed_files():
    bad = []
    for path, lines in _added().items():
        if path.rsplit("/", 1)[-1] in ALLOWED:
            continue
        bad += [f"{path} ({name}): {text.strip()[:80]}" for name, text in lines if any(s in text for s in SYMBOLS)]
    assert not bad, "the unsigned store call leaks outside the asset store and maipai_basekit.cc (a tool, a socket handler or the update code must never reach it):\n" + "\n".join(bad)


def test_the_call_is_made_only_in_maipai_basekit_cc_and_is_defined_in_the_store():
    added = _added()
    callers = {p for p, lines in added.items() if any("maipai_assets_put_image(" in t for _, t in lines)}
    names = {p.rsplit("/", 1)[-1] for p in callers}
    assert names <= {"maipai_assets.cc", "maipai_assets.h", "maipai_basekit.cc"}, names
    assert "maipai_basekit.cc" in names and "maipai_assets.cc" in names


def test_the_call_sits_in_a_function_only_the_boot_path_reaches():
    added = _added()
    text = "\n".join(t for _, t in added["firmware/main/hal/maipai_basekit.cc"])
    # the call is inside run_on_main, and run_on_main is named only by maipai_basekit_boot's scheduled lambda
    body = text[text.index("void run_on_main(") :]
    func = body[: body.index("}  // namespace")]
    assert "maipai_assets_put_image(" in func
    assert len(re.findall(r"maipai_assets_put_image\(", text)) == 1
    assert len(re.findall(r"\brun_on_main\(", text)) == 2  # its definition and the one call in the boot function
    boot = text[text.index("void maipai_basekit_boot(") :]
    assert "run_on_main(" in boot
    # maipai_basekit_boot is called from the kit registration only, and from no tool, socket, update or host message file
    callers = {p.rsplit("/", 1)[-1] for p, lines in added.items() if any("maipai_basekit_boot(" in t for _, t in lines)}
    assert callers == {"maipai_basekit.cc", "maipai_basekit.h", "maipai_kit.cc"}, callers

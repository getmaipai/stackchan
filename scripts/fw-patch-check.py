#!/usr/bin/env python3
"""Intent: prove every patch of firmware/patches/ORDER still applies, in order, in seconds (no build). Also checks the lists: every patch named in
the body recipe exists, every file in firmware/patches is in ORDER or MISPLACED, every ORDER row is a file.
How: a clean copy of the pinned bases (firmware/BASE, no build output, kept in ~/esp/stackchan-rebuild/.patch-base) is cloned (APFS copy on write)
into a scratch folder and the patches are applied one after another with git apply, the way scripts/fw-rebuild.sh does. Exit 0 pass, 1 fail.
Usage: python3 scripts/fw-patch-check.py [--lists-only] [--order FILE]
Placement: the machine that builds firmware (development only). Upstream: none."""
import os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "firmware" / "patches"
HOME = Path(os.environ.get("MAIPAI_FW_PATCH_HOME", Path.home() / "esp" / "stackchan-rebuild"))
BASE = HOME / ".patch-base"
SEED = Path(os.environ.get("MAIPAI_FW_REF_TREE", HOME / "main-ref"))  # any tree whose git history holds the pinned commits


def rows(path):
    return [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")]


def lists(order):
    bad = []
    misplaced = {l.split("|")[0].strip() for l in rows(P / "MISPLACED")}
    parked = {l.split("|")[0].strip() for l in rows(P / "PARKED")}
    in_order = set(order)
    for f in order:
        if not (P / f).is_file():
            bad.append(f"ORDER names {f} but the file is missing. Remove the row or add the patch.")
    for f in sorted(p.name for p in P.glob("*.patch")):
        if f not in in_order and f not in misplaced and f not in parked:
            bad.append(f"{f} is in firmware/patches but not in ORDER, MISPLACED or PARKED. Add it to ORDER (or PARKED with a reason), or delete the file.")
    body = ROOT / "host/maipai_body/bodies/stackchan/firmware"
    recipe = body / "recipe.sh"
    for name in sorted(set(re.findall(r"[A-Za-z0-9_.-]+\.patch\b", recipe.read_text()))):
        if not (body / "patches" / name).is_file():
            bad.append(f"recipe.sh names {name} but the body's patches folder has no such file. Fix the name in recipe.sh.")
    return bad[:20]


def git(*a, cwd=None, **k):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, **k)


def base_values():
    v = dict(l.split("=", 1) for l in (ROOT / "firmware/BASE").read_text().splitlines() if "=" in l and not l.startswith("#"))
    return v["outer_commit"], v["nested_commit"]


def ensure_base():
    outer, nested = base_values()
    stamp = BASE / ".stamp"
    if stamp.is_file() and stamp.read_text() == outer + nested:
        return
    if not (SEED / ".git").exists():
        sys.exit(f"fw-patch-check: no seed tree at {SEED}. Run bash scripts/fw-ref-tree.sh once, then retry.")
    shutil.rmtree(BASE, ignore_errors=True)
    r = git("clone", "-q", "--no-checkout", str(SEED), str(BASE))
    r2 = git("checkout", "-q", "--detach", outer, cwd=BASE)
    (BASE / "firmware").mkdir(exist_ok=True)
    r3 = git("clone", "-q", "--no-checkout", str(SEED / "firmware/xiaozhi-esp32"), str(BASE / "firmware/xiaozhi-esp32"))
    r4 = git("checkout", "-q", "--detach", nested, cwd=BASE / "firmware/xiaozhi-esp32")
    for x in (r, r2, r3, r4):
        if x.returncode:
            shutil.rmtree(BASE, ignore_errors=True)
            sys.exit(f"fw-patch-check: could not build the base from {SEED}: {x.stderr.strip()[:200]}. Run bash scripts/fw-ref-tree.sh --force, then retry.")
    stamp.write_text(outer + nested)


def main():
    args = sys.argv[1:]
    order_file = P / "ORDER"
    if "--order" in args:
        order_file = Path(args[args.index("--order") + 1])
    order = rows(order_file)
    t0 = time.time()
    bad = lists(order)
    for b in bad:
        print("FAIL lists:", b)
    if bad:
        return 1
    if "--lists-only" in args:
        print(f"fw-patch-check: lists ok ({len(order)} patches)")
        return 0
    ensure_base()
    scratch = Path(tempfile.mkdtemp(prefix="fwpc-", dir=HOME))
    try:
        work = scratch / "t"
        subprocess.run(["cp", "-cR", str(BASE), str(work)], check=True)
        for n, f in enumerate(order, 1):
            text = (P / f).read_text()
            m = re.search(r"^(diff --git|--- )", text, re.M)
            diff = text[m.start():] if m else ""
            r = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=work, input=diff, capture_output=True, text=True)
            if r.returncode:
                print(f"FAIL apply {n}/{len(order)} {f}\n{r.stderr.strip()[:600]}")
                print(f"Fix: {f} no longer applies after the patches before it. Rebase it onto the result of patch {n - 1}.")
                return 1
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"fw-patch-check: all {len(order)} patches apply in order ({time.time() - t0:.0f}s)")
    return 0


sys.exit(main())

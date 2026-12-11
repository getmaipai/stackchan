---
name: train
description: Assemble and run one firmware build train: batch the ready patches, run every host-side check first, build in the background, read only the memory report and verdict, then load the unit once. Use whenever firmware changes are ready to build or flash.
---

A train is many changes, one build, one load. The goal is as few firmware builds and unit loads as possible.

1. Collect the batch from the open patches in `firmware/patches/ORDER` and the train notes in `docs/design/` (there is no `.ledger/`; keep the manifest in `scripts/bench-trains/`). A change enters only if its host checks passed: `/sim-check` (tests and golden screens), `bash scripts/check.sh`, and a compile of the touched files where possible.
2. Write the train manifest: `scripts/bench-trains/<name>.json` (the bench manifest) with a 30 line note in `docs/design/` (items, checks passed, on-unit checks expected, what a failure would mean). Keep it under 30 lines.
3. Build in the background: `scripts/run-bg.sh train-<n>-build -- bash scripts/fw-rebuild.sh <TREE>` then `bash scripts/fw-build.sh <TREE> bench` (see their headers for kinds). While it runs, work on the next slice from the next ready slice; never wait idle.
4. When the build finishes, read only `.runs/train-<n>-build.status` and the memory summary (internal free estimate, flash per slot, static RAM). A failure prints at most five error lines; fix in the next train unless the unit is blocked.
5. Build and load once with `bash scripts/fw-ship-dev.sh TREE` (the only path: dev key and build number are added for you, it prints one verdict line; run it with `scripts/run-bg.sh`; see `docs/design/dev-ota.md`; `MAIPAI_LAB_URL` for another machine) and run `/gate` in the background; keep working on host streams meanwhile. Only one train uses the unit at a time.
6. Record the result in the train note (pass or fail per on-unit check, memory numbers, build id).
7. A hot-fix train is allowed once per cycle for a blocker only.

8. **The bench script (2026-11-18):** steps 5 and 6 are one deterministic script, `python3 scripts/bench-train.py scripts/bench-trains/<manifest>.json` (or `--queue QUEUE.json` for builds waiting). It flashes the app and the assets, puts the unit in the silent state (and back after every restart, because a restart resets it to volume 70), runs the soak and the checklist together, compares snapshots with the goldens (`host/tests/golden/tolerance.json`), and writes `.runs/trains/<name>/result.md` with PASS or FAIL for every check, the memory gate and the restart counter. Only failures and the touch-only items need a person. Batch about three patches per train.

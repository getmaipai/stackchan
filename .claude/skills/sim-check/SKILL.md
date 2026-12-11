---
name: sim-check
description: Run every non-hardware check against the virtual unit (host tests, golden screens) and print one line plus failing names only. Use after any change to core, host, web app or packs, before any firmware build.
---

0. `bash scripts/fresh-check.sh` first; a stale checkout is fast-forwarded before anything else.
1. Start both in the background and keep working: `bash scripts/run-bg.sh sim-tests -- bash scripts/test-fast.sh` (about 3 minutes) and `bash scripts/run-bg.sh sim-goldens -- python3 scripts/virtual-unit/scenarios.py` (screen goldens; exit 1 and one line per failing scenario). Do not poll; the completion notice is the trigger.
2. Read only `.runs/sim-tests.status` and `.runs/sim-goldens.status`. On ok, print one line: `sim-check ok (tests: <last "total" line of .runs/sim-tests.log>, goldens ok)`.
3. On failure read only the `FAILED` or `ERROR` lines of the log and, for a golden, the diff image path. Open the diff image once to judge it; a changed golden is accepted only after looking at it, then `python3 scripts/virtual-unit/scenarios.py --update <name>`.
4. A fresh checkout has no renderer yet (`scripts/test-all.sh` builds it too). If the goldens report `no renderer at ...`, say `sim-check: goldens NOT RUN` with the build command from the message (`MAIPAI_FW_TREE=<firmware tree> bash scripts/fw-face-render/build.sh <repo>/.runs/vu-build`); never report that as a pass.
5. Never claim a hardware property from this check (memory, timing, audio, Wi-Fi, servos, wake model); those need the bench train.

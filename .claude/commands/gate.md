---
description: Run the on-unit bench train in the background and report one line per check
---

The on-unit gate is the bench train. There is no `stackchan` command and no lease file; the unit is on the cable of the machine that holds it (check with the owner's note in `docs/design/` if unsure) and only one train runs at a time.
Start `bash scripts/run-bg.sh gate -- python3 scripts/bench-train.py scripts/bench-trains/<manifest>.json` in the background (manifests: `ls scripts/bench-trains`; add `--no-flash` to test the loaded build) and keep working. When it ends, read only `.runs/trains/<name>/result.md` (memory gate, restart counter, one PASS or FAIL per check). Print `gate PASS` or `gate FAIL: <check names>` plus the result path. Never paste the log.

No cable (step 26): `MAIPAI_LINK=1 MAIPAI_DEV_UNIT=<id> bash scripts/run-bg.sh gate -- python3 scripts/bench-train.py scripts/bench-trains/link-gate.json --link` runs the checks a dev image can answer through the lab host; load the image first with `bash scripts/fw-ship-dev.sh`. What still needs the cable is the table in `docs/design/dev-ota.md` ("Bench and gate scripts over the link").

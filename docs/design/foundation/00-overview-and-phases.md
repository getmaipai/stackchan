# Firmware foundation: layers, phases and the first work units

Placement: unit (plan). Carries out [the approved decision](../firmware-foundation-decision-2026-11-23.md) (option D: same base, own source
tree, six switchable layers, bottom layers proven first, extras last). Companion notes in this folder: features and stock disables (05),
movement (10), animation (20), updates (40), adoption (50), logging and safeguards (60), voice and wake (70); the test note is written in parallel.

## The six layers

One integer switch `CONFIG_MAIPAI_LAYER` (0 to 5, release default 5) plus a group switch per layer. Every existing feature switch gains a
`depends on` its group, so a layer image is one setting. Build kinds `layer0` to `layer5` in `scripts/fw-build.sh` set it.

| Layer | Holds | Group switch | Must be true before the next layer |
|---|---|---|---|
| 0 Base | stock tree with the off list (05): no vendor server, activation, vendor update, registry, Bluetooth, stock apps, public time or public roots | none (always) | builds; egress proof passes on the image; image size recorded |
| 1 Foundation | screen owner (covers, still face), signed update, first-boot rollback, crash dump, boot reason, memory report, restart guard, Wi-Fi setup, adoption, pairing, host link, storage worker | `MAIPAI_L1_FOUNDATION` | USB flash, wireless update and a forced rollback each ran once on the robot; one crash dump fetched and decoded by the host; 1 hour idle with no panic |
| 2 Voice | wake word, voice turn, stop word, mute and privacy cues, core sounds, offline label, turn state hub | `MAIPAI_L2_VOICE` | wake rate on the voice bench at least the 2026-11-15 value; 50 scripted turns with no drop; mic proven silent when muted |
| 3 Body | movement arbiter and limiter (10), head tools, touch, battery ladder, on-robot timers | `MAIPAI_L3_BODY` | servo door check passes; every limiter state seen with `self.motion.force`; a timer rings with the host off; 48 hour soak of layers 0 to 3 |
| 4 Face and screen | animation engine (20), kit face, banner, control sheet, pages | `MAIPAI_L4_FACE` | screen owner check passes; golden snapshots per state; frame p95 under 25 ms; 24 hour soak |
| 5 Extras | games, dances, extra kit faces, overlays, camera and photo, face seek (two switches, no camera in the foundation image), travel network, talk-over: one switch each | `MAIPAI_L5_EXTRAS` and the existing per-feature switches | per extra: off costs under 1 KB, 12 hour soak, seen on the real screen and written down |

Memory gate on every layer image (firmware-memory.md): `internal_free` median at least 40 KB and never under 24 KB (decision 2 of [ARCHITECTURE](ARCHITECTURE.md); phase 2 frees memory first), `int_big` at least
24 KB, `psram_min` above 6 MB, every one of our stacks with at least 1,500 bytes left. A table row per layer per build id.

## How a layer is proven on the robot

1. Host checks first (`sim-check`): pure-logic tests, protocol conformance, golden frames, hygiene and boundary checks. No flash on red.
2. Build the layer kind; read the memory report of the image (static RAM, flash per slot).
3. Load by dev wireless update (`scripts/fw-ship-dev.sh`). USB only in planned windows (`docs/design/stuck-boot-risks.md`).
4. Run the on-unit gate (`gate` skill) for that layer's rows; then the soak in the table; read the minute reports, not the log.
5. Write the layer's row: build id, date, memory numbers, soak hours, panics (must be 0), checks passed. A row with a gap does not count.

## Rollback

- Every image boots on trial (FM01): a reset before it confirms itself returns to the last kept image by itself.
- The daily robot runs today's full image with the phase 0 fixes. A layer image runs only in a soak window and is replaced by wireless update.
- A failed extra stays off in the released image (switch off) and does not hold the others.
- The source tree change (phase 1) is proven by a file-by-file hash match before anything is flashed; the old ORDER stays readable in git.
- Last resort: tag `stackchan-known-good-2026-10-20` and the saved settings backup (firmware-base.md, Rollback).

## Phases

Days are working days, judgment. "Coder" is the local Max coder (`pi-lane`, small decided tasks, at most 2 at once, refuses tasks that
are too big). The robot's soak hours set the floor; the coder shortens only the coding on the critical path.

| Phase | Ships | Acceptance gate | Days without coder | Days with coder |
|---|---|---|---|---|
| 0 Steady now | feature freeze; screen bus and flash crash fixes; ML02; wake settings back behind switches; debug file kept per build id; host decodes a dump; host dance fixes (10) | 24 hour soak, no panic; wake rate at least the 2026-11-15 backup; one dump decoded end to end; spoken dance moves the head | 2 | 2 |
| 1 Source tree | our code in `firmware/src/`, replaced stock files, seam patches (target under 80), old ORDER retired | rebuilt tree equals the 526-patch tree by file hash; all host tests pass; no flash needed | 2 to 3 | 1.5 to 2 |
| 2 Foundation image | memory first: free internal RAM to the 40 KB median and 24 KB floor (decision 2 of [ARCHITECTURE](ARCHITECTURE.md)); layer switches, one image of layers 0 to 3 with no camera, storage worker | each layer builds alone; off and compiled out within 1 KB; 48 hour soak; update, rollback and USB flash each once; memory table per layer | 3 to 4 | 2.5 to 3 |
| 3 Four owners | screen owner (layer 1), state hub (layer 2), movement arbiter, storage audit, their check scripts; reserved mobile-base slots (about 1 day, 0 bytes while off; nothing of the base is built before phase 4 ends) | host tests and script checks; 24 hour soak after each owner | 4 to 6 | 4 to 5 |
| 4 Extras return | faces and animation, banner and pages, games, dance, kit faces and overlays, face seek, travel | per group: memory gate, 12 hour soak, seen on screen | 5 to 8 | 4 to 6 |
| Total | | | 16 to 23 | 14 to 18 |

Where the coder saves time: phase 1 scripts run in parallel units; phase 2 switch edits are mechanical; in phases 3 and 4 the coding of
the next owner or group runs during the current soak, so the soaks become the whole critical path (4 owner soaks of 24 hours, 7 group
soaks of 12 hours). It cannot shorten phase 0 (soak and bench bound) or any soak.

Still needs Claude judgment (never a coder unit):

- Diagnosing the crashes from decoded dumps and choosing the fix.
- The conversion rules (which stock file is replaced whole, which gets a seam) and reading the hash-match differences.
- The owner interfaces (arbiter, screen owner, storage worker, state hub) and their check scripts' allowlists.
- Writing each unit's brief and failing test, reading every diff, running the gate, committing by file name.
- Robot sessions: flashing, gate runs, judging snapshots and soak reports.
- Risky surface: update, rollback, signing, pairing keys, mute and camera cues, lock.

## Work units for phases 0 and 1

Each unit: one goal, at most 6 files, a test the dispatcher writes first and sees fail, then `pi-lane run --brief ... --test ...`. Briefs
use `docs/templates/lane-brief.md` and name the test file as allowed (the coder may not edit other tests). Firmware units in phase 0 run
in a replayed tree; the dispatcher turns the diff into the patch. Units marked (C) are Claude's.

Phase 0:

| Id | Goal | Files | Failing test |
|---|---|---|---|
| P0-1 | Listening hold as a pure rule: `mml_hold_ex(m, listening, open_turn)` | `maipai_motion_limit_core.h`, `maipai_motion_limit.cc`, `motion_limit_core_test.c` | `bash scripts/test-fast.sh -k motion_limit` |
| P0-2 | A closing gate stops a move under way at the current angle (not only new targets) | `stackchan/motion/servo.cpp`, `maipai_motion_limit.{h,cc}` | same, new case "listening freezes a move" |
| P0-3 | Host dance ladder reads `ok` on each stage call; a refusal ends the dance with its reason and tries `self.robot.dance` | `dance_ladder.py`, `dance_wiring.py`, `test_dance_ladder_refused.py` | `bash scripts/test-fast.sh -k dance_ladder_refused` |
| P0-4 | Host finds the unit's dance session by its tool list, not a hello feature | `dance_wiring.py`, `test_dance_session.py` | `-k dance_session` |
| P0-5 | The end-of-dance center is exempt from the host charging gate | `head_gate.py`, `dance.py`, `test_head_gate_center.py` | `-k head_gate_center` |
| P0-6 | Debug file kept per build id, dump fetch and decode | see [60-logging-and-safeguards.md](60-logging-and-safeguards.md) | that note's tests |
| P0-7 | Wake settings back to the 2026-11-15 values, each behind a switch | see [70-voice-wake-and-listening.md](70-voice-wake-and-listening.md) | voice bench |
| P0-8 (C) | Screen bus and flash crash fixes from the decoded dumps | judgment first, then units | 24 hour soak |

Phase 1:

| Id | Goal | Files | Failing test |
|---|---|---|---|
| P1-1 | Classify each file of a replayed tree as ours, replaced or seam (rule: not in base; over 40 percent changed or on the fixed list; else seam) | `scripts/fw-src-classify.py`, fixture trees, `scripts/tests/test_fw_src_classify.py` | `python3 -m pytest scripts/tests/test_fw_src_classify.py -q` |
| P1-2 | Export: ours to `firmware/src/`, replaced to `firmware/replaced/` with its base commit, one seam patch per stock file with Intent and Placement | `scripts/fw-src-export.py`, `test_fw_src_export.py` | same runner |
| P1-3 | Assemble a tree from base plus src plus replaced plus seams | `scripts/fw-assemble.sh`, `test_fw_assemble.py` | same runner |
| P1-4 | Hash compare two trees, print differing paths, exit 1 on any | `scripts/fw-tree-hash.py`, `test_fw_tree_hash.py` | same runner |
| P1-5 | Host C tests read headers from `firmware/src/` instead of extracting from patches | `host/tests/firmware_order_cores.py` | `bash scripts/test-fast.sh -k core` (all 157 stay green) |
| P1-6 | Boundary and hygiene checks read Placement from seam headers and `firmware/src/PLACEMENT.tsv` | `scripts/boundary-check.sh`, its test | `bash scripts/check.sh` |
| P1-7 | Seam lint: one stock file per seam, header present, size cap | `scripts/seam-lint.py`, test | same runner |
| P1-8 (C) | Run the conversion on the real tree, judge the replaced list, prove the hash match, retire ORDER | | `scripts/fw-tree-hash.py` exit 0 |

Order: P0-1, P0-3 first (two coder slots), then P0-2 and P0-4, then P0-5. P1-1 to P1-4 pair up in two slots; P1-5 to P1-7 follow.

# 80 Test and bench strategy

Placement: repo tooling (scripts, host tests, bench lane). Verdict: PORT. The tests exist (157 C test files that compile our pure-logic headers on the PC, the host's Python suite, the virtual unit, the link-mode bench scripts); this design says what runs where, what each phase must pass, and how a crash becomes a test.

## What runs where

| Tier | Where | Time | What | Runs |
|---|---|---|---|---|
| 0 Host | any Mac, no robot | under 5 min | C tests in `host/tests/firmware` (built with `-Wall -Wextra -Werror`), the host's Python tests, `scripts/check.sh` (hygiene, boundary, PSRAM stack lint, and the new checks: screen owner, error-check ban, event table, servo door, stack frames), screen goldens from the renderer, the virtual unit (`sim-check`: protocol, behavior, goldens, languages, adapters) | every commit |
| 1 Build | build Mac, no robot | 5 to 15 min per image | every layer kind builds alone (`layer0` to `layer5`); the memory report (static internal RAM, image bytes against the 4,141,875 byte slot rule, delta per layer); compiled out against linked but off within 1 KB; the key scan (156); the build store write | every firmware change |
| 2 Gate | the robot, over the link, update by air only | 10 to 20 min | `bench-train.py --link` on `scripts/bench-trains/link-gate.json`: tool checks, memory floors, no restart, no new crash summary, the silent state | every image loaded on the robot |
| 3 Bench | the robot, on demand | 30 min to 72 h | `fw-voice-bench.py` (cable today), `fw-stress.py --link`, `fw-power-run.py`, the soak (below), the update round trip (U40-6) | phase gates and named questions |

Rules: the gate never needs the cable; a test that needs the network or wall-clock timing lives in tier 3, never in tier 0; the robot is updated only by air except in a planned window with the owner present (stuck-boot hazard, see 40). Tier 0 and 1 run before anything is loaded on the robot.

## Memory gate numbers (every tier 2 run)

The floors of the overview (one definition, also in 60): internal free median at least 40 KB and never under 24 KB, largest internal block at least 24 KB, PSRAM low above 6 MB, every one of our stacks at least 1,500 bytes unused; no panic, watchdog or self restart. Compare runs that start from the same robot state (the 2026-11-23 link runs moved by 25 KB with what the screen showed).

## Phase acceptance

| Phase | Must pass, with numbers |
|---|---|
| 0 Steady now | 24 h soak, 0 panics; voice bench wake hit not below the 2026-11-15 image on the same clips (70); one crash decoded end to end from the build store with function and line |
| 1 Source tree | every file of the converted tree hashes equal to the 526-patch tree; tier 0 all green; no flash |
| 2 Foundation image | each layer kind builds alone; off against compiled out within 1 KB per switch; 48 h soak; one USB install, one update by air, one forced rollback, each with its saved report; a memory table per layer |
| 3 Four owners | per owner (screen, storage, turn state, servo door): its check script fails on the old tree and passes on the new; tier 0 green; 24 h soak after each owner lands |
| 4 Extras return | per group: memory gate, 12 h soak, seen on the real screen by capture and written down; a group that fails stays off and does not hold the next |

## Soak test

`scripts/soak.sh <hours> [--layer N]` (new, over `fw-stress.py --link`, no cable). The robot sits on its stand on wall power with the host connected.

- Script for each hour: a voice turn every 10 minutes (clip injected through the lab host on a bench image, or the host's `self.audio.listen` with a spoken line from a speaker), a 1 minute timer every 30 minutes, a touch or tool call every 15 minutes, idle in between, the face on, extras as the layer says.
- Read every 60 s: the `mem` event, `wake_selftest` (must say `alive`), boot events, `heal_n`, host link drops.
- Pass: 0 panics, 0 watchdog resets, 0 self restarts, every memory sample above its floor, at most 1 host link drop per 12 h, `wake_selftest` alive in every sample, at most 1 false wake per 8 h.
- Output: `.runs/soak-<elf>-<hours>h.md` (15 lines: build, layer, hours, counts, lowest numbers, verdict) and the raw event lines beside it.

Why 24 h is the floor: 11 panics from 2026-11-20 to 2026-11-23 is about 3 a day, and the last two came after 11.7 h and 8.7 h of uptime. At 1 panic a day, a clean 24 h happens by luck 37 percent of the time; a clean 48 h 14 percent; 72 h 5 percent. So a crash fix counts as proven only after 72 h clean (phase 0 starts at 24 h to steady the daily robot, and runs on to 72 h in the background).

## How a crash becomes a regression test

1. A `boot reason=4` (or a watchdog reason) reaches the host. The host decodes it from the build store (U60-1) and writes `crashes/<date>-<elf>.txt` with function, file and line.
2. Sort it into one of three kinds and write the test before the fix:

| Kind | Test | Example from the 11 panics |
|---|---|---|
| Pure logic (a value, a state, an index) | a failing C test in `host/tests/firmware` that feeds the input that crashed | the core guards of SF83 (a count of zero, a modulo by zero) |
| A rule about tasks, buses or flash | a check script that fails on the tree that crashed (run it against the old tree as proof) | screen bus from two callers (A); flash from a PSRAM stack in `kit_compose` (B); a "must not fail" macro in a timer callback (C) |
| Timing on the robot only | a bench train entry with the steps that reproduce it, and a count to beat | compose a kit while a flash write runs, 50 times |

3. The fix lands with its test in one commit. The soak that follows must reach 72 h clean before the crash kind is closed in `docs/BACKLOG.md`.
4. A crash with no decode (no ELF) is a defect of the build store, fixed first.

## Where the local coder fits

The local Max coder (`pi-lane run`) writes code fast for small decided tasks: 1 to about 6 files, a test that fails first (it refuses to start when the test is already green), 2 jobs at once, `TOO_BIG` when a task is larger. Every lane unit in files 40 to 70 is cut to that size and names its failing test.

| Good fit | Not a fit |
|---|---|
| a pure core header and its C test | anything that needs the robot (gates, soaks, flashing, bench runs) |
| a host Python module and its test | seam patches into stock files before the phase 1 tree exists |
| a check script and its fixture test | design choices and wake setting choices (the bench decides) |
| a Kconfig switch and its text test | the conversion script of phase 1 (one bounded design job) |

How a unit runs: the brief starts from `docs/templates/lane-brief.md` (Placement line, PORT, REBUILD or SKIP verdict, the one spec file to read, the test command); `pi-lane run --worktree <abs> --brief <abs> --test "<cmd>" --edit <files> --detach --name <slug>`. The C tests run through the fast runner, for example `bash scripts/test-fast.sh -k update_core`. Batch Max jobs, because the model holds the hub's big model for 10 minutes after its last answer. The dispatcher reads the diff, runs `bash scripts/check.sh` and the tests beside the files, and commits by file name; the coder never commits.

## Lane queue (ready briefs, in order)

| Order | Units | Why first |
|---|---|---|
| 1 | U40-1 build store, U60-1 crash decoder | phase 0 needs one decoded dump |
| 2 | U60-2 error-check ban, U60-3 screen owner check, U60-7 lint flash list | they catch crash kinds A to C before the next build |
| 3 | U70-1 duplicate start, U70-2 `no_audio`, U70-6 wake switches | host-side voice fixes need no flash |
| 4 | U70-4 wake config, U70-5 listen core, U70-7 bench without a reset | ready for the phase 0 voice bench |
| 5 | U60-4 safe mode, U60-5 memory events, U60-6 event table, U60-8 dump over the link | phase 2 foundation image |
| 6 | U40-2 trial needs the host, U40-3 version layers, U40-4 layer 1 required, U40-5 size line | phase 2 update round trip |
| 7 | U50-1 to U50-5 | phase 2 adoption checks |
| 8 | U70-3 cue marks, pre-roll switch | after the bench shows the first-word loss |

Two units run at once, never two on the same files. A unit that comes back `FAILED` twice is cut smaller or moved to a Claude agent with a written reason.

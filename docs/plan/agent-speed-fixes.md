# Agent speed, accuracy and no-cable plan

Written 2026-11-22. Version 2: re-checked against `main` at 78fc278a (the first version was audited on a checkout 1,604 commits behind and had wrong claims about tests).

Goal: a small decided change lands in about 5 minutes instead of 20 to 25; a fresh session finds the right file without searching; a change that passes the checks is right on the robot; and the robot never needs the cable to the desktop for daily work.

## How to use this list

- The steps are in compounding order. Each one makes every later step faster or safer, so do them in order inside a stage. Stages can overlap only where "Parallel" says so.
- Each step has: finding, change, files, and a "done when" check that can fail.
- OWNER means it needs Jesse's yes first (a rule, a hook, a settings file, money, or the update safety path). Ask all OWNER items of a stage in one question box at the start of that stage.
- Numbers come from three audits (24 hours of transcripts: 12 sessions, 48 helpers, 3,451 tool calls; a snapshot of `main`; outside practice). Verify any path against the code before writing it into a doc.
- After each stage, re-run the measurement in step 34 and write the numbers under "Scoreboard" at the end of this file.

## Where the time went

- Process and waiting: about 85 percent. Polling loops 290 minutes; check, land and background runs 105 minutes; 511 git calls (15 percent of calls); asks 38 minutes plus idle gaps.
- Not knowing the codebase: about 15 percent. Most re-read files are process scripts, not code.
- Helpers are fast once briefed: median 64 seconds and 13 calls to the first edit. The delay is the relay around them.
- A session worked for hours on a checkout 1,604 commits behind `main` without noticing.
- Sessions started here often drive Home worktrees. Stage 6 copies the pattern there.

---

## Stage 0: stop the bleeding (about 1 hour, pays back the same day)

### 1. Every session starts on current `main`
- Finding: this worktree was 5 days and 1,604 commits behind. Everything read there was wrong or missing (test scripts, the wireless update script, 3,500 files).
- Change: add `scripts/fresh-check.sh`: prints one line and exits non-zero when the checkout's base is more than 20 commits or 12 hours behind `origin/main`; the message says how to fast-forward or start a new worktree. Call it first in `scripts/check.sh` and from the brief template. Add one line to `AGENTS.md` "Commands".
- OWNER part: have the session start hook run it and print the result.
- Done when: a session on a stale checkout sees the warning in its first minute.

### 2. Fix the `sim-check` skill
- Finding: `.claude/skills/sim-check/SKILL.md` still says "run `<the repo's sim check command>`".
- Change: put in the real commands: `bash scripts/test-fast.sh` (about 3 minutes) and `scripts/virtual-unit/scenarios.py` for the screen goldens, with the one-line output format. Check the `train` and `gate` skills and the `gate` and `status` commands for the same gap.
- Done when: running the skill as written works on a fresh checkout.

### 3. Coordinator makes small edits itself (OWNER)
- Finding: coordinators made 10 edit calls in 12 sessions. A CSS change took 25 minutes through a helper.
- Change: in `AGENTS.md` "Who does the work", add: a decided change of at most 3 files with a test that can fail is edited by the session that holds the context. Helpers are for parallel lanes, long builds, flashing and wide reads. While routing steps 1 and 2 have no credits, one dated line states the standing reason, and briefs drop the per-brief reason paragraph. The org `CLAUDE.md` gets the matching line.
- Done when: median request-to-landed for small changes is under 8 minutes.

### 4. No polling loops
- Finding: 16 sleep loops hit the 600 second cap in one session (about 170 minutes); one helper polled for 25 of its 62 minutes.
- Change: line in `AGENTS.md` "Working economically" and in `docs/templates/lane-brief.md`: never wait with a sleep loop; start helpers and long commands in the background and keep working; the completion notice is the trigger. Give `scripts/run-bg.sh` a `--wait` mode that exits when the run ends, so one background call replaces a loop.
- OWNER, optional: extend the hook that blocks `sleep N` to block `until` and `while` sleep loops.
- Done when: zero Bash calls end at the 600 second cap the next day.

### 5. What needs an ask (OWNER wording)
- Finding: 17 asks, 38 minutes, one before a plain landing.
- Change: short list in `AGENTS.md`: ask only for money, something that cannot be undone, a live hub ship, a rule change, a safety gate, credentials. Landing, lab host restart and loading the bench robot are approved in advance. All questions go in one box at the start.
- Done when: no ask before a plain landing the next day.

---

## Stage 1: one command that proves a change (speed and accuracy together)

### 6. `scripts/verify.sh <host|ui|fw|docs>`
- Finding: `check.sh` runs no tests, the linter is configured but never run, and sessions assemble their own check sequence each time.
- Change: one entry point, one result line, exit code is the verdict.
  - `host`: lint, changed tests (step 7), then `check.sh`.
  - `ui`: `scenarios.py` screen goldens plus the dashboard checks.
  - `fw`: patch apply check (step 17), C core tests, firmware build gate in the background.
  - `docs`: the docs part of `check.sh`.
- Put the four lines in `AGENTS.md` "Commands" and in the brief template as the `Test:` line.
- Done when: every landed change in a day names the `verify.sh` mode it passed.

### 7. Changed-files test selector
- Finding: the fast suite takes about 3 minutes, the full one about 6; nothing picks tests for a change. 700 test files.
- Change: `scripts/test-changed.sh`: maps each changed file to tests that import it (import scan, cached in `.runs/`), plus same-name tests, plus a small hand map for the giants (`app.py`, `run_loop.py`, `bodies/stackchan/turn.py`, `xiaozhi/server.py`, `settings_page.py`). Falls back to `test-fast.sh` when the map finds nothing. The full suite still runs in the background before landing.
- Done when: a one-file change gets a verdict in under 30 seconds.

### 8. Lint in the gate
- Change: run the configured linter on `host` in `check.sh` and in `.githooks/pre-commit` (changed files only in the hook). Fix or baseline existing findings first so the gate starts green.
- Done when: an unused import fails the commit.

### 9. Loud skips
- Finding: without a firmware reference tree the virtual-unit and golden tests skip quietly, so "green" can mean "not run".
- Change: `test-all.sh`, `test-fast.sh` and `verify.sh` print `SKIPPED N virtual-unit tests: <reason and the command that fixes it>` as the last line, and `verify.sh ui` fails when they skip.
- Done when: a run without the tree cannot be reported as a pass for a screen change.

### 10. Less git and shell plumbing
- Finding: 511 git calls; the same `cd <worktree> && grep` prefix 341 times in one session; stale shells missing `timeout`.
- Change: a wrapper that sources the https git env file itself; one landing command that prints one line; a line in `AGENTS.md`: search with the search tool and a path; remove the `timeout` dependency or fall back with a clear message.
- Done when: git calls per landed change drop below 8.

---

## Stage 2: the map (a fresh session knows where things are)

Parallel: steps 11 to 16 are docs and can run beside Stage 1, with one writer for `AGENTS.md`.

### 11. Code map
- Finding: no module map on `main`. `AGENTS.md` is 57 lines of rules and commands.
- Change: `docs/design/CODEMAP.md`, hand-written, at most 100 lines, names not line numbers: the host package areas (`app.py`, `cli.py`, `run_loop.py`, `config.py`, settings group, `brain/`, `hal/`, `link/`, `bodies/`, faces and pages, i18n and packs, `dashboard/`, `static/`, `selftest/`, `measure/`, `moves/`, `presence/`, `initiative/`), `bodies/stackchan` (`turn.py`, `xiaozhi/server.py`, `avatar/`, `firmware/`), firmware folders, ports and their owning files, the vendored spec, the virtual unit, the invariants in one line each.
- Explain the two patch folders: `firmware/patches` (526 letter-id patches plus `ORDER` and `MISPLACED`) and `host/maipai_body/bodies/stackchan/firmware/patches` (130 numbered, used by `recipe.sh` and `scripts/patch-replay.sh`). Say which is current and where a new patch goes. If one is dead, file its removal.
- One line in `AGENTS.md`: read the map first.
- Done when: a helper given only `AGENTS.md` and the map names the right file for 8 sample tasks with no search.

### 12. Recipes: "where do I change X"
- Change: `docs/design/recipes.md`, one short block each (files in order, function or table to extend, `verify.sh` mode, convention): add a host web endpoint; add a settings key (keys, page, UI, i18n); add a firmware patch (folder, id, header lines, `ORDER`); change a protocol message or tool (`schema/tools.json`, server, conformance test); add a test (naming, markers `unit_only`, `bundle`, `slow`); change the dashboard; add a phrase or language entry; add a face, overlay or screen and its golden; load a build onto the robot without the cable (step 21).
- Done when: each recipe was followed once by a helper with no extra search.

### 13. Script index and process sheet
- Finding: `scripts/` has 156 entries and no index; process scripts are the most re-read files.
- Change: generate `scripts/INDEX.md` (one line per script from its `Intent:` header; add the header where missing) with a `--check` mode in `check.sh`. Write `docs/dev/process.md`, at most 80 lines: the exact invocation, flags in real use, duration and the two common failures for the worktree, check, verify, landing, background-run and firmware build scripts. Known traps: judge `check.sh` by exit code only; source the https git env before git on the Studio; hygiene hooks run on commit.
- Done when: a fresh session lands a change with zero reads of the scripts themselves.

### 14. Index that can be read and cannot go stale
- Finding: `docs/design/INDEX.md` is 4,775 lines, no hook regenerates it, and `make-doc-indexes.py --check` does not cover it.
- Change: split per area (host, firmware, tests, docs, scripts), drop the 526 patches and 700 tests into their own lists, fall back to the module docstring for the one-line purpose, regenerate in pre-commit, and fail `check.sh` when stale.
- Done when: the host index is under 400 lines and a stale index fails the check.

### 15. Stale and dated docs
- Finding: `firmware-base.md` says about 130 patches; `patch-map.md` lists old numbered patches; `architecture.md` says the own-LLM brain is not built; 51 dated notes in `docs/design` and 33 in `docs/dev`.
- Change: correct or retire the three files (fold what is true into the code map). Move dated notes to `history/` folders with a one-line banner "history, the code wins", and list them separately in the index.
- Done when: every file left in `docs/design/` describes the code as it is.

### 16. Scoped rules, brief template, and the big file
- Change: `.claude/rules/` files that load only when matching paths are touched: `firmware/**` (patch header, memory gate, placement line, dev key and build number), `host/tests/**` (naming, markers, golden rule), settings files (the recipe). Each under 20 lines. `docs/templates/lane-brief.md` gains required `Files:`, `Test:` and `Done when:` lines, and the `lane-brief` skill refuses a brief without them.
- `host/maipai_body/app.py` is 5,795 lines: generate a route and area list into the code map (a script, checked for freshness). Splitting the file is a backlog item, not part of this plan.
- Check that the flash hazard, the dev update rules and the live host runtime are in repo docs (`docs/design/dev-ota.md`, `stuck-boot-risks.md`, `docs/dev/recovery-paths.md`, `stackchan-service.md`), not only in private session memory; fill what is missing, with no owner-specific or homelab details.
- Done when: helper median calls before first edit drops from 13 to under 8.

---

## Stage 3: firmware changes that are right the first time

### 17. Patch apply check in the gate
- Finding: nothing in the default gate proves the 526 patches still apply in `ORDER`; a bad patch is found at build time, minutes later.
- Change: a short script that runs `git apply --check` through `ORDER` on the reference tree (`scripts/fw-ref-tree.sh` already builds it), wired into `verify.sh fw`. Add a drift check: every patch named in `recipe.sh` exists, and every file in `firmware/patches` is in `ORDER` or `MISPLACED`.
- Done when: a patch with a bad hunk fails in under 20 seconds.

### 18. Faster firmware builds
- Finding: `fw-rebuild.sh` replays all 526 patches every time; no compiler cache; default 2 build jobs.
- Change: cache the applied tree by the hash of the `ORDER` prefix so only patches after the first changed one are replayed; turn on the compiler cache; set jobs from the core count; record before and after times in `docs/dev/test-speed.md`.
- Done when: a one-patch change rebuilds in under a third of today's time.

### 19. Generated files and ratchets
- Change: a test that regenerating `schema/tools.json` equals the committed file; `scripts/i18n-gaps.py --max N` as a gate that fails when the gap count grows; firmware build gate listed as a named background step in `verify.sh fw` output.
- Done when: a tool added in a patch without the schema fails the check.

### 20. Type check on the core files
- Change: a type checker on a short allow-list (`run_loop.py`, `config.py`, `settings_keys.py`, the brain interface, the link client), run by `verify.sh host`. Grow the list only when a file is clean.
- Optional trial: the Python language-server plugin for one day; keep it only if step 34's numbers improve.
- Done when: a wrong argument type in those files fails before the tests run.

---

## Stage 4: no cable for daily work

What exists today on `main`: a signed wireless dev update (`scripts/dev-ota.sh`, `scripts/dev-ota-sign.py`, lab host route), build numbers `10000 + 10*SF + n`, signature and build-number guards, a first-boot trial with rollback to the other slot, remote crash summary, restart, camera park and dev screen capture. App images need no cable already. What still needs the cable or a person: first flash, bootloader, partition table, saved-settings reset, both slots bad, the stuck power-on state (10 second power cut), serial logs, raw core dumps, seeing the camera or the motion.

Order matters here: the safety net comes before anything that makes the cable rarer.

### 21. One command to build and load without the cable
- Finding: the path works but is several manual steps, and one missed variable (the dev key or the build number) makes an image that refuses later updates and needs the cable.
- Change: `scripts/fw-ship-dev.sh`: picks the next free build number, refuses to build without the dev key, builds, signs, pushes through the lab host, waits for the verdict, prints one line (validated, rolled back, failed, refused, timeout) plus build tag, uptime and reset reason. `MAIPAI_LAB_URL` lets it run from any machine on the home network. The `train` skill and recipe use only this. Time seven real updates and write the number down (none is measured today).
- Done when: a build made without the key cannot be produced by the documented path, and the update time is known.

### 22. Safety net: host contact required, boot-count guard (OWNER, risky surface)
- Finding: the first-boot trial marks an image good after 60 seconds without a crash even if it never reaches the host. An image with dead Wi-Fi validates and becomes unreachable; only the cable recovers it.
- Change: in dev images, mark good only after the host was reached; add a saved boot counter that rolls back to the other slot after 3 restarts without host contact. Touches the first-boot rollback patch area; full check, review, and a PC test in `host/tests/firmware/update_core_test.c` where such an image rolls back.
- Done when: the PC test passes and one deliberate bad image on the bench robot comes back on the old slot by itself.

### 23. Logs without serial
- Change: dev-image-only ring of recent log lines in memory, a tool to read its tail over the paired link, a host route and a `stackchan logs` command. Compiled out of release builds, with a test that the release build lacks it (same pattern as the dev capture test). Run the memory gate.
- Done when: the last 200 log lines can be read from any machine on the home network with the cable unplugged.

### 24. Every update reports itself
- Change: after each wireless update the host pulls the log tail, crash summary, reset reason and boot count into the status verdict; `fw-ship-dev.sh` prints them on any non-validated result and saves them to `.runs/`.
- Done when: a failed update needs no second command to see why.

### 25. See the robot remotely
- Change: dev-only camera snapshot tool and host route (same piece scheme as screen capture, refused during privacy look, never stored by default). One `stackchan look` command saves the screen capture and the camera frame side by side. Sessions judge the result themselves instead of asking for a look.
- Done when: a session can confirm a face change and a head move from another room.

### 26. Bench and gate scripts over the link
- Finding: `stackchan gate`, `fw-serial.py`, `fw-detect-bench.py`, `fw-voice-bench.py`, `fw-power-run.py` and `fw-stress.py` read serial.
- Change: give each a link mode that uses steps 23 to 25 where the measurement allows; list the ones that truly need serial.
- Done when: the on-unit gate runs with the cable unplugged.

### 27. Power cut without a person (OWNER, small purchase)
- Finding: the stuck power-on state clears only after 10 seconds without power.
- Change: a network-controlled power switch with local control on the robot's supply, and `scripts/robot-power-cycle.sh` on the host. Nothing leaves the home. `fw-ship-dev.sh` offers it on timeout. Note: a robot on battery ignores a wall switch; document the battery switch position that makes it work.
- Done when: a stuck robot recovers from the keyboard.

### 28. Updates while away from home (OWNER, access path)
- Change: expose the lab host dev routes through the existing private-network gate used for the playground, with the same one-time-link sign-in; no new outbound path from the robot. Test that an unauthenticated call is refused.
- Done when: `fw-ship-dev.sh` works from the laptop off the home network.

### 29. Cable fallback that is not the desktop (OWNER, small purchase, do last)
- Change: a small always-on computer next to the robot serving its serial port on the home network; `fw-coredump.py`, `fw-serial.py` and `stackchan_flash_nonvs.py` accept a network port address. Covers first flash, bootloader, partition table and raw dumps, so the robot can live anywhere. With steps 21 to 28 this is rarely used.
- Stays on the cable for good: bootloader and partition table writes. Never do them wirelessly.
- Done when: a full first flash works with the robot in another room.

---

## Stage 5: lighter sessions

### 30. Session start and length (OWNER, user-level hook)
- Finding: 4 compactions, two transcripts over 5 MB, a start hook that spends a turn on a question.
- Change: the hook prints the newest handoff path and its first three lines instead of asking. Helper reports stay at 15 lines in `.runs/<slice>.result.md`.
- Done when: no session passes 3 MB before a handoff.

### 31. Decisions in one place
- Change: a short `docs/design/decisions.md`, one line per settled decision with its date, so sessions stop reopening them. New entries come from the feature ledger where it already records them.

---

## Stage 6: carry over and measure

### 32. Same pattern in the Home repo
- The most re-read files in the transcripts (`wt.sh`, `land.sh`, `dev.sh`, `BACKLOG.md`) are Home's. Repeat steps 1, 6, 7, 11, 12, 13 there in its own session.

### 33. Regression test for the plan itself
- Change: 8 sample tasks (one per recipe) saved as a script that asks a small helper to name the file and the command using only `AGENTS.md`, the map and the recipes. Run it when the map changes.

### 34. Scoreboard
- The transcript analysis scripts are in `~/.claude/handoffs/agent-speed-scripts/`. Run them after each stage and record: commits behind `main` at session start; Bash calls ending at the 600 second cap; reads of process scripts; git calls per landed change; request-to-landed minutes for small changes; helper calls before first edit; asks per day; firmware rebuild minutes; wireless update minutes; times the cable was needed.

## Scoreboard

| Measure | Before (2026-11-22) | After stage 0 | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Small change, request to landed | 20 to 25 min | rules landed 2026-11-22; measure next day | verify.sh and land.sh landed; measure next day | map, recipes and process sheet landed 2026-11-22; measure next day |  |  | handoff hook prints path and first 3 lines (tested); measure next day | measure next day |
| 600 second cap hits per day | 16 | hook blocks sleep loops (tested); measure next day | one verify.sh call replaces the check sequence; measure next day |  |  |  |  | 4 (grep of the cap message, last 24 h; measure next day to confirm) |
| Process-script reads per day | about 300 | not changed by stage 0 | not changed by stage 1 | process sheet landed; script index waits on Stage 1; measure next day |  |  | decisions.md and 15-line report rule landed | measure next day |
| Git calls per day | 511 | not changed by stage 0 | land.sh and gitx.sh landed; measure next day |  |  |  |  | 564 (all sessions, last 24 h) |
| Helper calls before first edit | 13 | 3-file rule landed; measure next day | not changed by stage 1 | map, recipes and scoped rules landed; helper test below; measure next day |  |  |  | 11 median (39 subagents that edited, last 24 h) |
| Test verdict for a one-file change | about 3 min | not changed by stage 0 | test-changed.py: about 15 s (health.py, 7 test files) |  | type check of 5 core files in 1.6 s inside verify host; translation ratchet at 295 |  |  | measure next day |
| Bad patch or stale tool schema found | at build time, minutes later | not in stage 0 | not in stage 1 | not in stage 2 | 5 s (scripts/fw-patch-check.py, 523 patches in order; tools schema drift check in verify fw) | | | measure next day |
| Firmware rebuild after a one-patch change | 232 s (2 jobs, no cache) | not in stage 0 | not in stage 1 | not in stage 2 | 65 s (ccache plus 12 jobs; cold cache 118 s; patch replay is only 8 s, so no prefix cache) | | | 65 s (Stage 3 figure carried; not re-measured in stage 6) |
| Wireless update time | not measured | not in stage 0 | not in stage 1 | not in stage 2 | not in stage 3 | step 21: 7 of 7 updates validated; push to validated 62 to 74 s (median 65 s); build and load together 82 to 96 s (first run 141 s) | | 65 s push to validated (step 21 figure carried; not re-measured in stage 6) |
| Cable needed | daily | not in stage 0 | not in stage 1 | not in stage 2 | not in stage 3 | steps 21 to 26: no cable for wireless loads, logs, look, the memory gate and the stress run; still needed: first flash, bootloader, partition table, assets partition, stuck power-on, voice bench, stack margins. Steps 27 to 29 (2026-11-23, software only, no hardware bought): power-cycle script and switch driver tested on a fake switch (stuck power-on then needs a switch); dev routes reachable away from home with the token sign-in, default off, tested on loopback; serial tools accept rfc2217:// and socket:// ports, tested on a loopback fake (first flash from another room is untried) | | measure next day |
| Commits behind main at session start | not measured | | | | | | | 1653 behind and 14 ahead (diverged branch; new work branch from main) |
| Asks per day | not measured | | | | | | | 18 top-level questions (last 24 h, all sessions) |


## Sessions

One stage per session, fresh session each time. Stage 0 first and alone. Then Stage 1 (scripts) and Stage 2 (docs) can run side by side: Stage 1 owns `scripts/` and `.githooks/`, Stage 2 owns `docs/` and `.claude/`, and Stage 2 hands its `AGENTS.md` lines to Stage 1. Stage 3 after 1. Stage 4 after 1 and 3, steps strictly in order. Stage 5 and 6 any time after 0.

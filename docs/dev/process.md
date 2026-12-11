# Process sheet: land a change without reading the scripts

Run from the repo root (or your worktree). Judge every script by its exit code, never by words in its output. Each script's own header (`# Intent:`, `# Usage:`) is the full reference; this page is the order and the traps.

## Start
1. Mac Studio only, before any git command: `source /Users/jessetorres/Developer/github.com/getmaipai/home/data-scratch/bin/https-git.env` (SSH to GitHub hangs; this sets an https rewrite for that process only).
2. `bash scripts/fresh-check.sh` prints one line; exit 1 means the checkout is stale (more than 20 commits or 12 hours behind `origin/main`). Fix: `git fetch origin`, then rebase or fast-forward onto `origin/main` before reading code. `check.sh` runs it first.
3. Once per clone: `bash scripts/install-hooks.sh` (sets `core.hooksPath` to `.githooks`; the pre-commit hook runs the hygiene check on staged files, the commit-msg hook on the message).
4. Read `docs/design/CODEMAP.md`, then the recipe in `docs/design/recipes.md`.

## Check
| Script | Use | Time | Common failures |
|---|---|---|---|
| `bash scripts/hygiene-check.sh [paths]` | spelling, banned words, em dashes, filler words; no paths means staged files | seconds | FAIL word list missing (`~/.config/maipai/no-mention-words.txt` must exist); an em dash or filler word in prose: reword |
| `bash scripts/check.sh` | the gate: fresh-check, hygiene on all files, boundary, face-trace, golden stamp, dashboard words, conflict markers | minutes | stale checkout (fast-forward); golden stamp stale after an `ORDER` change (regenerate, see recipes); last line says `check: ALL PASSED` or `FAILED (exit N)` |
| `bash scripts/test-fast.sh [pytest args]` | host suite without `slow` tests, 4 processes (`JOBS=N`) | about 3 min | a failing test name; pass `-k name` to rerun one |
| `bash scripts/test-all.sh` | the whole suite, run before landing | about 6 min | no firmware reference tree: build it with `bash scripts/fw-ref-tree.sh`; `MAIPAI_E2E=0` skips the end to end |
| `python3 scripts/golden-stamp.py --check` | goldens match `firmware/patches/ORDER` | seconds | stale: regenerate in the same landing |

Every script is listed with its purpose in `scripts/INDEX.md` (generated; `python3 scripts/make-script-index.py`). Read it instead of opening scripts.

Docs-only change: `bash scripts/hygiene-check.sh <files>` is enough, then `check.sh`.

## Background runs
- `bash scripts/run-bg.sh NAME -- cmd args...` writes `.runs/NAME.log` and `.runs/NAME.status` (`running`, `ok` or `fail` plus seconds) and prints at most 3 lines. Start it with the Bash tool's background option; the completion notice is the trigger.
- `bash scripts/run-bg.sh --wait NAME` blocks until the run ends; exit 0 ok, 1 fail, 2 the run died or no such name. Never write `sleep`, `until` or `while` loops to wait.
- Read the status file and, on failure, only the `FAILED` or `ERROR` lines of the log.

## Firmware build
1. `bash scripts/fw-rebuild.sh TREE [--compile-every N] [--kind plain|bench|gate]` replays `firmware/patches/ORDER` onto the pinned bases in `firmware/BASE`. Fails with "the patch no longer applies": rebase that patch onto the tree. Patches in `MISPLACED` skip their compile step.
2. `bash scripts/fw-build.sh TREE KIND [JOBS]` builds one image (`plain`, `bench`, `gate`, `nofont` is the shipped kind and the default). Output in `TREE/firmware/build-<kind>/`; success prints `BUILD OK`. Run both through `run-bg.sh`.
3. `bash scripts/fw-ref-tree.sh` keeps the one reference tree that the goldens and unit checks use (`MAIPAI_FW_TREE_ROOT`); it rebuilds only when `ORDER` changed.
4. Load without the cable: `bash scripts/fw-ship-dev.sh` (builds with the dev key and the next build number, signs, pushes, prints one verdict line; run it with `scripts/run-bg.sh`). Flashing and the memory gate go through the train skill.

## Land
1. Commit by file name (`git add path ...`, never `-A` or `.`), one logical change per commit. The pre-commit hook runs the hygiene check; fix and commit again, never skip hooks.
2. `bash scripts/check.sh` exit 0, plus `scripts/test-fast.sh` (or `test-all.sh` for code) exit 0.
3. `git fetch origin`; if `main` moved, `git rebase origin/main` in your own branch; re-run `check.sh` only if the rebase touched your files.
4. `git push origin HEAD:main` (fast-forward only; the https env from Start must be sourced). Then remove your worktree and branch.

## Known traps
- A filtered `check.sh` output once hid a failure: use the exit code and the final `check:` line.
- A checkout 1,604 commits behind `main` was worked in for hours: run `fresh-check.sh` first.
- A new firmware patch without `# Placement:` fails `boundary-check.sh`; one that joins `ORDER` stales the goldens.
- Hygiene hooks run on every commit, including docs: no em dashes, no names of other projects.

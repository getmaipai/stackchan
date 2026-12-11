# Stage 2 hand-off to Stage 1 (owner of scripts/, .githooks/ and AGENTS.md)

Stage 2 does not edit these files. Apply each item in the order listed; each says where it goes.

## From step 11 (code map)
- `AGENTS.md`, under "Commands" (or the first line after the intro): add
  `Read docs/design/CODEMAP.md first: it names the file for each area, the two firmware patch folders and where a new patch goes.`
- Backlog: `host/maipai_body/bodies/stackchan/firmware/patches/` (130 numbered patches, old base) should be retired when `recipe.sh` and `scripts/patch-replay.sh` are. File it in `docs/BACKLOG.md` format if that file exists.

## From step 13 (script index)
Stage 2 wrote `docs/dev/process.md`. The script index lives under `scripts/`, so Stage 1 applies it:
- Add `scripts/make-script-index.py`: one line per entry in `scripts/` from its `# Intent:` header (or the first docstring line for `.py`), writing `scripts/INDEX.md`; `--check` fails when stale.
- Run `python3 scripts/make-script-index.py --check` from `scripts/check.sh` next to `make-doc-indexes.py --check`.
- About 80 entries lack an `# Intent:` header (`grep -L '^# Intent:' scripts/*`); add one line each.
- Add to `docs/dev/process.md` a line pointing at `scripts/INDEX.md` once it exists (or tell Stage 2).

## Step 14 (index split): wholly Stage 1, Stage 2 did not touch it
`scripts/repo-map.sh` writes the one 4,775-line `docs/design/INDEX.md` (counts by area: tests 935, patches 520, host 912, scripts 380, docs 1,444 lines). It lives in `scripts/`, the pre-commit hook and `check.sh`, so it is Stage 1's. Spec:
- Write `docs/design/INDEX.md` as a short front page that links the per-area files; write `docs/design/index/host.md`, `firmware.md`, `tests.md`, `docs.md`, `scripts.md` (the host index must stay under 400 lines: list modules and subpackages, not the 150 `i18n_*` and `settings_ui_p_*` files one by one, group them by prefix).
- List `firmware/patches/*.patch` (520 lines) and `host/tests/test_*.py` (about 700) as one-line-per-family lists in their own files, not in the host index.
- One-line purpose: first comment, else the module docstring first line (the current grep misses docstrings and prints "no header").
- Regenerate from `.githooks/pre-commit`; make `scripts/check.sh` fail when any index file is stale (`repo-map.sh --check`).
- Step 15 moves dated notes into `docs/design/history/` and `docs/dev/history/`; the index lists them in a separate "history" section. Run the generator after Stage 2 lands.

## Step 15 (stale and dated docs): what Stage 2 did and what is left
- Moved 50 dated notes with no citation from code, tests or scripts to `docs/design/history/` and `docs/dev/history/` with a one-line banner; links and bare filename mentions in docs were rewritten. `patch-map.md` moved to history too. `firmware-base.md` and `architecture.md` were corrected.
- 34 dated notes stay put because code, tests, patches or scripts cite or read them (for example `host/tests/test_stackchan_train4.py` reads `docs/design/train4-2026-11-16.md`; `scripts/release-report.py` reads `docs/dev/frame-cost-baseline-2026-11-18.md`; `scripts/gate-check.py` and `scripts/make-doc-indexes.py` name others). To finish: update those citations, then move the notes. List: `git grep -l -F -f <(ls docs/design docs/dev | grep -E '20[0-9]{2}-[0-9]{2}-[0-9]{2}')`.
- `scripts/make-doc-indexes.py` hand-written text links some dated dev pages (faces, head); keep in step if they move.
- `docs/design/INDEX.md` was regenerated with `scripts/repo-map.sh` after the moves.

## From step 16 (rules, brief template, the big file)
Done by Stage 2: `.claude/rules/firmware.md`, `host-tests.md`, `settings.md` (path-scoped, under 20 lines each); `docs/templates/lane-brief.md` now has required `Files:`, `Test:` and `Done when:` lines and the `lane-brief` skill refuses a brief without them; dev-key build rule added to `docs/design/dev-ota.md`; the host runtime checkout (service, update, rollback) added to `docs/dev/stackchan-service.md`. The flash hazard was already in `docs/design/stuck-boot-risks.md` and `recovery-paths.md` covers the older setup paths.
For Stage 1 (scripts and `AGENTS.md`):
- Add `scripts/make-app-map.py`: lists `app.py` classes and their `def` names with line spans, writes `docs/design/app-map.md`, `--check` fails when stale; call the check from `scripts/check.sh`. Add one line to `docs/design/CODEMAP.md` Entry points: "`app.py` areas and routes: `docs/design/app-map.md` (generated)".
- Optional: a `scripts/check.sh` test that `.claude/rules/*.md` stay under 20 lines.
- `AGENTS.md` (Stage 1 or the coordinator): keep it under 100 lines when adding the CODEMAP line from step 11 (now 61 lines).

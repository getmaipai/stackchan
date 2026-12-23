# Recipes: where do I change X

Each block: files in order, what to extend, the check, the convention. Paths from `docs/design/CODEMAP.md`; `host/` paths are under `host/maipai_body/` unless full. Checks are `bash scripts/test-fast.sh -k <name>` for host tests and `bash scripts/check.sh` before landing (judge by exit code).

## Add a host web endpoint (settings page API)
1. `settings_page.py`: add a key to `SettingsBackend.routes_get` (the handler returns `(status, content_type, body)`) or `routes_post` (returns `(status, json dict)`) and a method that handles it; a route every bot serves goes into commons `settings_backend.py` instead. The handler gets `path`; local-admin-only routes check `local_admin is not True` and return 403 with a plain sentence.
2. Dashboard routes (a different server) go in `stackchan_dashboard.py` (`get_route`, `post_route`).
3. Test: copy the nearest route test in `host/tests/test_stackchan_settings_page.py`. Check: `scripts/test-fast.sh -k settings_page`.
Convention: every error body says what went wrong and what to do; dev-only routes are gated by an env flag such as `MAIPAI_DEV_UNIT_TOOLS`.

## Add a settings key
Start in `host/maipai_body/settings_keys.py` (the key constant), then `host/maipai_body/app.py` (the behavior). The page row is last.
1. Name: a `*_KEY` constant in `settings_keys.py`, or a plain key like `look_on_wake` for robot behavior.
2. Apply: the `apply_settings` handler in `app.py` (search `values.get("look_on_wake")` for the pattern) sets the behavior field; the state payload nearby returns it with its default.
3. Page: a row in the matching `settings_ui_p_<page>.py` (`swRow(T('Label'), sv.key, on=>put({key:on}), {help:T('key_help')})`).
4. Words: a `settings.ui.<key>` and `settings.ui.<key>_help` entry in an `i18n_<area>.py` catalog (all languages; copy `i18n_wake.py`), registered in `i18n.py` next to the other catalogs.
5. Test: `host/tests/test_stackchan_<feature>.py` (default, set, off). Check: `scripts/test-fast.sh -k <feature>`.

## Add a firmware patch
1. Folder: `firmware/patches/` (current series). Never the numbered folder under `bodies/stackchan/firmware/`.
2. Name: `<family><NN>-<slug>.patch`, the next free number in your family (`ls firmware/patches | grep ^SF | tail -3`).
3. Header lines first: `# Intent:`, `# Placement:` (`unit`, ...), `# Upstream:` only for edits to upstream files, then the diff.
4. Add one row to `firmware/patches/ORDER` after the patches it depends on.
5. Check: `bash scripts/fw-rebuild.sh <tree>` applies the whole list clean; then `scripts/check.sh` (boundary check fails a patch without `# Placement:`). If screens change, regenerate goldens (see the golden recipe).
6. Build and flash through the train skill; memory gate on every step.

## Change a protocol message or a unit tool
Start in `schema/tools.json` (generated; never hand-edit it) from the firmware patch side.
1. Firmware tool lives in a patch (see above). Then `python3 scripts/virtual-unit/tools_extract.py` rewrites `schema/tools.json`; `--check` fails when stale.
2. Virtual unit side: `unit_tools.py` (and `unit_behaviors.py`) so the virtual unit answers the tool.
3. Host caller: `bodies/stackchan/adapter.py`; voice socket messages are in `bodies/stackchan/xiaozhi/server.py`, face socket in `bodies/stackchan/avatar/`.
4. Tests: `host/tests/test_script_tool_names.py` (names match the schema), `host/tests/test_vu_tools_<area>.py` (virtual unit tool behavior), `host/tests/test_second_robot_conformance.py` (shared shape).
Check: `python3 scripts/virtual-unit/tools_extract.py --check`, then `scripts/test-fast.sh -k test_script_tool_names`.

## Add a test
- File `host/tests/test_<area>.py`, function `test_<what>`; share fakes from `host/tests/*_fakes.py` and `conftest.py`.
- Markers (declared in `host/pyproject.toml`): `unit_only` (needs the real robot), `bundle` (builds a hub bundle), `slow` (minutes; left out of `scripts/test-fast.sh`, run by `scripts/test-all.sh`). Use `pytest.mark.skipif` for missing tools.
- A real failure becomes a regression test first. C core tests: `host/tests/firmware/<name>_core_test.c`.

## Change the dashboard
- Page: `static/dashboard.html`, `static/dashboard.js`, `static/dashboard.css`. Data: the shared `maipai_bot_host.dashboard` server and telemetry, with this bot's `stackchan_dashboard.py`. Shell and words: `dashboard_shell.py`, `i18n_dash.py`.
- Preview with `bash scripts/dev-dashboard.sh`, open it and judge a screenshot. Check: `scripts/test-fast.sh -k dashboard` and `scripts/dashboard-words-check.py` (run by `check.sh`).

## Add a phrase or a language entry
- Spoken phrase packs: `phrase_packs.py` and `language_packs.py`. Page words: the `i18n_<area>.py` catalog for that page, registered in `i18n.py`. The page asks for every key in every language; missing languages read English until written.
- Check: `scripts/test-fast.sh -k i18n` and `python3 scripts/i18n-gaps.py` lists gaps.

## Add a face, overlay or screen, and its golden
- Faces: `faces.py`, `kit_faces.py`, `face_kit_recipes.json`; overlays: `overlays.py`, `overlay_table.json`; screens on the unit are firmware patches (UI and UX families).
- Goldens: `host/tests/golden/` are made for one `firmware/patches/ORDER` (hash in `golden-order.sha1`). Regenerate: `bash scripts/fw-ref-tree.sh`, then `MAIPAI_FW_TREE_ROOT=<tree> python3 scripts/virtual-unit/scenarios.py --update`, look at the changed images, run it again without `--update` (must print "clean"), commit goldens and stamp. `python3 scripts/golden-stamp.py --check` verifies.

## Load a build onto the robot without the cable
- `bash scripts/fw-ship-dev.sh [TREE]` is the one command: it picks the next free build number, refuses without the dev key, builds, signs, pushes through the lab host, waits and prints one verdict line (about 90 s for a rebuild plus load). `MAIPAI_LAB_URL` runs it from another machine. It calls `scripts/dev-ota.sh BUILD_DIR SF [n] [--unit ID] [--dry-run]`, which refuses an image without the `DEV-KEY-BUILD` marker. Use only this for daily loads.
- Logs without the cable: `stackchan logs --lines 200` (dev images only; `docs/design/dev-ota.md`, "Logs without serial").
- Needs the lab host running (`scripts/run-host-lab.sh`) and the dev public key built into the image. Background and the unit-side facts: `docs/design/dev-ota.md`. Never use esptool resets as the first choice: `docs/design/stuck-boot-risks.md`.
- What the robot says about every area, in one call: `stackchan map` (read-only tools only; the areas come from `docs/design/foundation/00-how-it-works.md`).
- See the robot without being in the room: `stackchan look` (dev images; screen and camera side by side, saved outside the repository).
Check: `bash scripts/dev-ota.sh BUILD_DIR SF --dry-run` prints the plan without loading; judge by exit code.

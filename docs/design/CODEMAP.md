Read docs/design/foundation/00-how-it-works.md first; it is generated from systems.json and code, and `stackchan map` shows the live robot.

# Code map

Before you answer any question about how something works, read `docs/design/foundation/00-how-it-works.md`: one page per area, with the owner, the files, the status and the read-only proof on the robot. The pages are generated from `docs/design/foundation/systems.json` and the code (`scripts/gen-how-it-works.py`); `stackchan map` prints the same areas with what the robot reports right now.

Read this after `AGENTS.md`. Names, not line numbers. Paths are relative to `host/maipai_body/` unless they start with `firmware/`, `scripts/`, `docs/`, `schema/` or `host/`.
A path here that does not exist is a defect: fix this file in the same commit that moves the file.

## Entry points
- `app.py` areas and routes: `docs/design/app-map.md` (generated).
- `cli.py` (`stackchan` command), `run_loop.py` (the run loop), `app.py` (5,795 lines; the body, behavior, link stack and settings wiring), `hub_host.py` (`maipai-bot-host`), `service_cmd.py` (the launchd service), `supervisor.py`.
- `config.py` holds the `robot.toml` model (pydantic; the dashboard port default is 8052 on 127.0.0.1). `host_address.py` holds the voice server address (default port 8765). `host/robot.example.toml` is the sample.

## Host areas
- Brain: commons `bot-host` package at `commons/bot-host/src/maipai_bot_host/` (`brain/`, `brain_setup/`, and `brain_route.py`; `interface.py` the seam, `own_llm.py` own LLM, `intent_router.py` which tool a sentence needs (`docs/design/intent-router.md`), `home.py` Home adapter, `fake.py`). `brain_page.py` stays in the body host. `config.py` composes the shared models with StackChan's unit and package settings. A feature needs a body half and a brain half.
- HAL and link: `hal/` (`seam.py`, `envelope.py`, `errors.py`); `link/` (`client.py` and `lifecycle.py` hub connection and reconnect, `offline.py`, `discovery.py`, `roster.py`, `replay.py`, `commands.py`, `channel.py`).
- Bodies: `bodies/stackchan/` (this robot), `bodies/fake/` (the stand-in client the tests use: `client.py`), `bodies/table.py` (this bot's body rows; the table mechanism is `maipai_bot_host.bodies.registry`).
- Settings: `settings_page.py` (`SettingsBackend` extends the shared `SettingsBackendBase` of the pinned package: the generic routes live there, this bot's own routes are its `routes_get` and `routes_post` tables), `settings_server.py` (the HTTP handler and Host checks), `settings_keys.py` (key names), `unit_settings.py`, `settings_ui*.py` (page shell, `settings_ui_p_<page>.py` one per page), `settings_sim.py`.
- Settings pages by name: `settings_ui_p_<page>.py` (ai, behavior, characters, games, home, language_coach, network, packs, personalize, remote, system, time, voice, wifi and more; `ls host/maipai_body/settings_ui_p_*`); a toggle goes on the page that matches its topic (behavior for robot reactions).
- Dashboard: the server, the launcher and the telemetry are `maipai_bot_host.dashboard` in the pinned package; this bot adds `stackchan_dashboard.py` (pairing routes and page, page files, the launcher's body) and `dashboard/server.py` (the shared server that keeps its `pairing_store`), (the page shell is `maipai_bot_host.dashboard_shell` in the pinned package), `static/` (`dashboard.html`, `.js`, `.css`; header and page text are in `dashboard.html` and the words in `i18n_dash.py`).
- Sprite face (variants 2 and 3; the Big eyes stay the default until it passes on glass): `docs/design/faces/board-face.json` (the one parameter file), `scripts/export-face-sprites.py` (renders and packs it into patch SF255a), `scripts/glass-diff.py` (the real-glass gate), the player `maipai_facesprite_core.h` (a new file in `firmware/patches/SF255b-board-face-sprite-player.patch`). Plan: `docs/design/faces/glass-fidelity-plan.md`.
- Faces, overlays, screens: `faces.py`, `kit_faces.py`, `face_kit_*.json`, `overlays.py`, `overlay_table.json`, `scenes.py`, `picture_faces.py`, `expression/` (motion worker, step table, hooks registration; the engine is `maipai_bot_host.expression.engine`), `characters/`, `character_pack.py`.
- Language and packs: `i18n.py` plus `i18n_<area>.py` (one per area; add phrases to the area file), `i18n_fill/`, `i18n_tier1/`, `language_packs.py`, `phrase_packs.py`, `packs.py`.
- Presence and motion: `presence/` (attention, arbitration, doa, knock, night), `moves/` (library, player, recorder, teach), `initiative/` (alarm, offer).
- Speech and vision: `speech/`, `vision/`, `mouth_cues.py`, `speaker_*.py`.
- Install and update: `install_*.py`, `host_update.py`, `host_release.py`, `dev_ota.py`, `service_handover.py`, `asset_signing.py`.
- Measure and self-test: `measure/` (bench, battery, link loss), `selftest/` (`stackchan.py`, `stackchan_wiring.py`; the runner is `maipai_bot_host.selftest`), `bench.py`, `chaos.py`.
- Virtual unit: `virtual_unit.py`, `virtual_robot.py`, `unit_*.py`, plus `scripts/virtual-unit/` (end-to-end, golden frames, face and dance sims).
- Safety: `child_gate.py`, `local_guard.py`, `remote_trust.py`, `legal.py`.

## bodies/stackchan
- `adapter.py` (body to firmware commands), `turn.py` (one spoken turn), `xiaozhi/server.py` (the voice websocket; also `pairing.py`, `tls.py`, `link_security.py`, `watchdog.py`, `provision.py`), `avatar/` (`server.py`, `codec.py`: the face socket), `measure/`, `firmware/` (host-side build and release scripts, see below).
- Feature modules sit beside them by name (`alarm_commands.py`, `games.py`, `dance*.py`, `gaze.py`, `privacy.py`, `profile.py`, `reactions.py`, `renderer.py`).

## Firmware
- `firmware/BASE` pins the upstream bases. `firmware/configs/sdkconfig.<kind>.defaults` is one file per build kind. `firmware/games/` holds game packs. `firmware/tailnet/` holds the private-network library pins and patches.
- Two patch folders:
  - `firmware/patches/` is CURRENT (the 2026-11-18 series on ESP-IDF 6.1.1). Letter-id files (`A01`, `C04`, `SF12`, `UX03`) plus numbered ones; `ORDER` is the replay list, `MISPLACED` lists patches repaired by a later one. `scripts/fw-rebuild.sh TREE` replays `ORDER`; `scripts/fw-build.sh TREE KIND` builds. A new patch goes here, with `# Intent:`, `# Placement:` and (for upstream edits) `# Upstream:` header lines, and a row in `ORDER`.
  - `host/maipai_body/bodies/stackchan/firmware/patches/` is the OLD numbered series (130 files) used by `firmware/recipe.sh` and `scripts/patch-replay.sh`, kept for the old base and as the porting spec. Do not add patches there. Retiring it is a backlog item (see the hand-off note).
- Host-side firmware tooling: `bodies/stackchan/firmware/` (`recipe.sh`, `release.sh`, `verify.sh`, `bump.sh`, `flash_manifest.py`, `pins.toml`, `update_header.py`).
- Tests for C cores: `host/tests/firmware/*_core_test.c`.

## Shared shapes
- `schema/` (`tools.json`, `base-tools.json`, `character.json`, `asset-kinds.json`, `memory-budget.json`, `power-model.json`, `game-names.json`, `licenses.json`). `host/spec-vendor/` is the vendored spec snapshot (`MANIFEST.sha256`, `STAMP.md`); `scripts/spec-drift-check.sh` checks drift. Never edit it by hand.

## Tests, scripts, docs
- `host/tests/` (about 700 `test_<area>.py`; fakes in `*_fakes.py`; `golden/`, `fixtures/`, `stackchan_sim/`). Markers: `unit_only`, `bundle`, `slow` (`host/pyproject.toml`). Fast run: `scripts/test-fast.sh`; full: `scripts/test-all.sh`.
- `scripts/` (about 150 entries; process scripts in `docs/dev/process.md`). `host/scripts/` is robot-facing tools (flash, measure, record).
- `docs/design/` is design, `docs/dev/` is developer notes, `docs/user/` is user pages, `docs/plan/` is plans.

## Invariants (one line each)
- No dependency on another MaiPai repo except the pinned commons `bot-host` package; shared shapes stay vendored snapshots and `scripts/hygiene-check.sh` checks the boundary.
- An optional feature that is off costs no memory; every firmware step runs the memory gate.
- The robot is complete without Home; Home features are connections, not copies (`scripts/boundary-check.sh`).
- Every error message says what went wrong and what to do.
- Firmware flashing: use OTA or the camera park path first (`docs/design/stuck-boot-risks.md`).

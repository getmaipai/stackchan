# How it works: Tests and how to prove a change

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `tests-and-proof`. Systems: none. Status: partial. Checked against the code of 2026-11-25.

A change is proven in three steps, from cheap to costly. First on the computer: `scripts/verify.sh host|ui|fw|docs` runs the checks that fit the change and prints one line. Second on the virtual unit: the real C face code and the unit's tool handlers run on the computer, and screens are compared with golden pictures. Third on the robot: the bench train loads an image, soaks it and reads the memory numbers over the link. Only the third step proves anything the unit measures: memory, timing, audio, camera, radio and servos. The first two are dry runs. `scripts/land.sh` then lands the commit; it does not test.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| `scripts/verify.sh <mode>`: one result line, exit code is the verdict, log in `.runs/verify-<mode>.log`. `host`: lint, typecheck, i18n ratchet, `test-changed.py`, `check.sh`. `ui`: reference tree, screen goldens (`scenarios.py`), dashboard words, dashboard tests, fails on skipped virtual-unit tests. `fw`: `fw-patch-check.py`, tools schema check, reference tree, firmware pytest files. `docs`: hygiene on changed files, claims, captions, funding, reading grade, indexes, screenshots | none (tooling) | `scripts/verify.sh:35-62`, `scripts/skip_report.py` | shipped | none on the unit. On the computer: `bash scripts/verify.sh docs` (writes only under `.runs/`) |
| `scripts/check.sh`: the full gate. Runs no tests. Hygiene over every file, boundary, systems manifest, lint, face-trace, eFuse, spec drift, golden stamp, character check, key scan, leak sweep, docs checks, index checks, feature ledger. The last line is always `check: ALL PASSED` or `check: FAILED`; judge it by exit code | none (tooling) | `scripts/check.sh:1-54` | shipped | none on the unit. On the computer: `bash scripts/check.sh` |
| Test runners: `test-all.sh` (4 pytest processes, includes tests marked `slow`, about 6 minutes), `test-fast.sh` (same without `slow`, about 3 minutes), `test-changed.py` (only tests that import the changed module, falls back to `test-fast.sh`; `--list` prints and runs nothing) | none (tooling) | `scripts/test-all.sh`, `scripts/test-fast.sh`, `scripts/test-sharded.py`, `scripts/test-changed.py:1-5`, `host/pyproject.toml:147` | shipped | none on the unit. On the computer: `python3 scripts/test-changed.py --list` |
| Virtual unit: the real face renderer and a Python model of the unit's tool handlers. Scenario script steps (tool calls, time advance, touch) end in a frame; `scenarios.py` compares it with `host/tests/golden/face/<scenario>.png` and runs layout checks. Needs a firmware reference tree (`scripts/fw-ref-tree.sh`, path from `scripts/ref-tree.py`). The tool list is generated from the patches and checked against the firmware sources | none (tooling) | `scripts/virtual-unit/scenarios.py`, `scripts/virtual-unit/vunit.py`, `scripts/virtual-unit/tools_extract.py`, `scripts/ref-tree.py`, `docs/dev/virtual-unit-fidelity.md` | shipped | none on the unit. On the computer: `python3 scripts/virtual-unit/tools_extract.py --check` |
| Golden stamp: the goldens are made for one `ORDER`; `golden-order.sha1` holds its hash. `check.sh` fails when `ORDER` changed and the goldens were not regenerated in the same landing | none (tooling) | `scripts/golden-stamp.py`, `host/tests/golden/golden-order.sha1`, `host/tests/golden/tolerance.json` | shipped | none on the unit. On the computer: `python3 scripts/golden-stamp.py --check` |
| C core tests: `host/tests/firmware/*_core_test.c` (165 `.c` and `.cc` files) compile the pure `*_core.h` headers on the computer. The headers are rebuilt by applying all of `ORDER` to an empty folder, so a test sees what the unit runs. 15 of the `test_firmware*.py` files pass `-Werror` to the compiler. Skipped when no C compiler exists | none (tooling) | `host/tests/firmware/`, `host/tests/firmware_order_cores.py:1-25`, `host/tests/test_firmware_c_cores_final.py`, `host/tests/test_firmware_fx_cores.py:68` | shipped | none on the unit |
| On-unit gate: `bench-train.py <manifest> --link` with `scripts/bench-trains/link-gate.json`: a 60 second soak, heap sampled every 10 seconds, 4 tool checks, 1 item left to a person, floors 40,000 / 24,000 / 24,000 / 16,000. It puts the unit in a silent bench state and restores it. A number not measured fails. `fw-stress.py` adds `psram_min` and stack margins; `gate-check.py` the frame and voice numbers | none (tooling) | `scripts/bench-train.py:1-30,42-96`, `scripts/bench-trains/link-gate.json`, `scripts/fw-stress.py`, `scripts/gate-check.py`, `docs/dev/gate-numbers.md` | shipped | none read-only: `bench-train.py` changes unit state (silent mode, volume 0). Read-only substitute: `self.version.get` memory fields and `self.diag.run` |
| `scripts/land.sh`: needs a clean tree and a branch that is not `main`; fetches, rebases on `origin/main`, regenerates the script, repo and feature indexes, pushes `HEAD:main` fast-forward only, prints one line. It runs no check | none (tooling) | `scripts/land.sh:5-27`, `scripts/gitx.sh` | shipped | none on the unit |
| Bench and dev tools on the unit that tests call: `self.bench.*` (serial tool path, face counters, head and power probes, asset use), `self.logs.read`, `self.camera.snap_*`, `self.screen.record_*` | none (tooling) | `fw:main/hal/maipai_bench.cc:11`, `fw:main/hal/maipai_logring.cc:5,55`, `fw:main/hal/maipai_capture.cc:468`, `fw:main/Kconfig.projbuild:388-395` | partial | `self.logs.read` and `self.screen.record_status` (dev images only; a release image has neither). `self.diag.run` and `self.version.get` are in every image |

## Known gaps

- `AGENTS.md` and `scripts/verify.sh:6` say `verify.sh fw` replays the patch order and builds the bench image. The code runs `fw-patch-check.py` (applies the patches, builds nothing), the tools schema check, the reference tree and the firmware pytest files (`scripts/verify.sh:50-55`).
- `docs/design/foundation/80-test-and-bench-strategy.md` names `scripts/soak.sh` as the soak runner and counts 157 C test files. `scripts/soak.sh` does not exist, and the folder holds 165 `.c` and `.cc` files.
- `scripts/land.sh` does not run `verify.sh` or any test; the lane must run them first (`scripts/land.sh:3`).
- The virtual unit does not prove what the unit measures: counters, timing, camera, radio, the real servo speed cap (`docs/dev/virtual-unit-fidelity.md:33`).
- `bench-train.py` cannot run read-only; every on-unit gate run changes the unit's sound and mute state and puts it back.

## Unproven

- UNPROVEN: the golden stamp matches the current `ORDER` of this checkout. Deciding check: `python3 scripts/golden-stamp.py --check` (exit 0).
- UNPROVEN: the on-unit gate passes on the bench robot at build 12524. Deciding check: read `self.version.get` fields `internal_free`, `internal_min`, `internal_big`, `psram_min` and compare them with the floors above; a full soak result needs `bench-train.py` and its `result.md`.
- UNPROVEN: every C core test builds with `-Wall -Wextra -Werror` as doc 80 says. Deciding check: `grep -L Werror host/tests/test_firmware*.py` lists the wrapper files that name no such flag.

## From the code

Everything below is read from the code on each run.

Unit tools (19): `self.bench.asset_use`, `self.bench.head_read`, `self.bench.i2c_scan`, `self.bench.inject`, `self.bench.ir_rx`, `self.bench.ir_tx`, `self.bench.nfc_probe`, `self.bench.noise`, `self.bench.set_head`, `self.face.bench_caption`, `self.face.bench_fps`, `self.face.bench_mode`, `self.face.bench_run`, `self.face.bench_speak`, `self.face.snapshot`, `self.screen.capture_begin`, `self.screen.capture_end`, `self.screen.capture_piece`, `self.system.restart`.

Build switches its patches add (5): `CONFIG_MAIPAI_BENCH_IR`, `CONFIG_MAIPAI_BENCH_IR_TX`, `CONFIG_MAIPAI_DEV_CAPTURE`, `CONFIG_MAIPAI_FACE_BENCH`, `CONFIG_MAIPAI_SERIAL_TOOLS`.

Firmware files its patches touch (41; the number is how many patches): `firmware/main/hal/maipai_facebench.cc` (6), `firmware/main/hal/maipai_capture.cc` (5), `firmware/main/Kconfig.projbuild` (4), `firmware/main/hal/hal_mcp.cpp` (4), `firmware/main/hal/maipai_bench.cc` (3), `firmware/main/hal/maipai_capture_core.h` (3), `firmware/main/hal/maipai_facebench.h` (3), `firmware/main/CMakeLists.txt` (2), `firmware/main/hal/hal.cpp` (2), `firmware/main/hal/maipai_mic3.cc` (2), `firmware/main/hal/maipai_powerprobe.cc` (2), `firmware/main/hal/maipai_serial_tools.cc` (2), `firmware/main/hal/board/stackchan_display.cc` (1), `firmware/main/hal/hal_servo.cpp` (1), `firmware/main/hal/maipai_capture.h` (1), `firmware/main/hal/maipai_daily.cc` (1), `firmware/main/hal/maipai_facefx.h` (1), `firmware/main/hal/maipai_fx.cc` (1), `firmware/main/hal/maipai_fx.h` (1), `firmware/main/hal/maipai_ir_core.h` (1) and 21 more.

## Patches

18 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `V01` | V01-serial-tool-path | CMakeLists.txt, Kconfig.projbuild, maipai_daily.cc, maipai_serial_tools.cc and 1 more |
| patch `H01` | H01-face-bench-tools | Kconfig.projbuild, stackchan_display.cc, hal.cpp, hal_mcp.cpp and 4 more |
| patch `L06` | L06-bench-latency-trace | hal_mcp.cpp, maipai_bench.cc, maipai_lat.h, application.cc and 2 more |
| patch `V20` | V20-face-bench-counters-and-ab-switch | hal.cpp, maipai_facebench.cc, maipai_facebench.h |
| patch `V24` | V24-face-bench-counters-2 | maipai_facebench.cc, maipai_facebench.h |
| patch `FI03` | FI03-bench-snapshot-includes-top-layer | maipai_facebench.cc |
| patch `FI06` | FI06-snapshot-includes-overlays-and-effects | maipai_facebench.cc, maipai_fx.cc, maipai_fx.h |
| patch `NX04` | NX04-snapshot-includes-the-system-layer-keypad-visible | maipai_facebench.cc |
| patch `SF23` | SF23-bench-head-and-tone-medians | maipai_bench.cc, maipai_mic3.cc, maipai_mic3_core.h |
| patch `SF43` | SF43-edge-corrections | maipai_bench.cc, maipai_linkkey_core.h, maipai_linkpair.cc, maipai_linkpsk.cc and 4 more |
| patch `SF50` | SF50-bench-ir-nfc-probes | CMakeLists.txt, Kconfig.projbuild, hal_mcp.cpp, maipai_ir_core.h and 1 more |
| patch `SF65` | SF65-bench-head-read-probe | hal_servo.cpp, maipai_powerprobe.cc |
| patch `SF79` | SF79-bench-asset-use-probe | maipai_powerprobe.cc, assets.cc, assets.h |
| patch `SF177` | SF177-dev-screen-capture | Kconfig.projbuild, hal_mcp.cpp, maipai_capture.cc, maipai_capture.h and 2 more |
| patch `SF184` | SF184-capture-on-blink | maipai_capture.cc, maipai_capture_core.h |
| patch `SF185` | SF185-kit-blink-diagnostics | maipai_capture.cc, maipai_capture_core.h, maipai_kit.cc, maipai_kitface.cc and 2 more |
| patch `SF206` | SF206-capture-off-main-stack | maipai_capture.cc |
| patch `SF226` | SF226-restart-tool-and-null-safe-parse | maipai_capture.cc, maipai_kit_core.h |

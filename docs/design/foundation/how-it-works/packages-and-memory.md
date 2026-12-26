# How it works: Packages and the memory gate

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `packages-and-memory`. Systems: `store`, `guard`. Status: partial. Checked against the code of 2026-11-25.

Optional features come in two kinds. Host packages sit in `host/maipai_packages/`. Each one is off in `robot.toml` until the owner switches it on, and the host imports its code only after that. Unit packs (language, font, game, sound, phrase, pantry, kit) are installed into the asset store, a 382 sector region of flash. The unit refuses a pack unless its 128 byte header carries a valid Ed25519 signature for the kind. Every firmware change is then judged by one rule: the memory numbers must stay above fixed floors, and an optional feature that is off must leave no code or strings in the image.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Host packages: 8, all `enabled = false` by default: `memory_notes`, `home_assistant`, `coding_companion`, `wake_word_maker`, `pantry`, `interpreter`, `language_coach`, `web_search`. Each package is imported only after its `robot.toml` switch is on (`build_brain`, the own-LLM search gate and the `_start_*` functions). The boundary check bars Home imports | none (host side of `store`) | `host/maipai_packages/`, `host/maipai_body/config.py:66-135,270-310`, `host/maipai_body/app.py:5030-5160`, `scripts/boundary-check.sh:27-33` | shipped | none on the unit: host side. On the computer: `bash scripts/boundary-check.sh` |
| Asset store on the unit: 11 kinds (`language`, `font`, `style`, `look`, `game`, `sound`, `phrase`, `pantry`, `heard`, `kit`, `kitfirst`), slots and size limits per kind, a 382 sector pool of 4,096 bytes with an 8 sector directory ring. `style` and `look` are retired and erased at boot. `heard` and `kitfirst` are written by the unit and hidden from the list | `store.assets` | `schema/asset-kinds.json`, `fw:main/hal/maipai_assets_core.h:40-46`, `fw:main/hal/maipai_assets.cc:394-424` | shipped | `self.assets.list` fields `region_bytes`, `free_bytes`, `dir_ok`, `installing`, `kinds[].items[].state` |
| Signing: trust 0 kinds need the release key (or a dev key built into a dev image); trust 1 (`look`, `pantry`) is the owner's content checked by hash and length over the paired link; trust 2 is unit only. The host verifies the same pair before it sends: `verify_pair` | `store.assets_host` | `host/maipai_body/asset_signing.py:1-35`, `fw:main/hal/maipai_assets_core.h:40`, `host/maipai_body/asset_transport.py` | shipped | none read-only: install tools change state. `self.assets.list` shows only what was accepted |
| Host asset delivery and the pack files (`packs.py`, `language_packs.py`, `phrase_packs.py`) | `store.assets_host` | `host/maipai_body/packs.py`, `host/maipai_body/language_packs.py`, `host/maipai_body/phrase_packs.py`, `host/maipai_body/kit_assets.py` | shipped | `self.assets.list` field `kinds[].active_slot` |
| Memory budget table: 59 items (23 screens, 22 features, 6 language packs, 4 tasks, 3 overlays, 1 picture face) with internal, PSRAM and flash cost. Only 6 are `measured` or `verified`; 25 are `placeholder`, 26 `estimate`. The virtual unit reads it and fails a scenario that leaves something loaded | `store` | `schema/memory-budget.json`, `scripts/virtual-unit/memory_model.py:1-25` | partial | none read-only: it is a plan, not a unit reading |
| Memory gate floors (one definition in `docs/dev/gate-numbers.md`): `internal_free` median at least 40,000 bytes; `internal_min` (lowest) at least 24,000; `internal_big` (largest block) median at least 24,000 and lowest at least 16,000; `psram_min` above 6,000,000; every task stack at least 1,024 bytes unused. `scripts/fw-stress.py` checks every one of them (and a fragmentation ratio); `scripts/bench-train.py` checks the four internal numbers only | `guard` | `schema/memory-budget.json` (`gate`), `scripts/fw-stress.py:36-40,216`, `scripts/bench-train.py:42-96`, `scripts/bench-trains/link-gate.json` | shipped | `self.version.get` fields `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min`, `psram_big` |
| Memory line: one WARN log line every 10 seconds, tag `SystemInfo`: `mem internal_free=N internal_min=N int_big=N psram_free=N psram_min=N`. Compiled only with `CONFIG_MAIPAI_MEMORY_LINE` (the `gate` and `bench` overlays), so the shipped `nofont` image has no such line | `guard` | `fw:xiaozhi-esp32/main/system_info.cc:152-160`, `firmware/configs/sdkconfig.gate.defaults`, patch TN05 | partial | log line `SystemInfo: mem internal_free=` through `self.logs.read` (dev images and bench kinds only) |
| `self.diag.run` memory checks: `mem/internal` fails under 8 KB largest block and warns under 24 KB; `mem/psram` reports KB free | `guard` | `fw:main/hal/maipai_diag.cc:30-37,105-106` | shipped | `self.diag.run` field `text` (lines for `mem internal` and `mem psram`) |
| Off costs nothing: `scripts/off-cost.sh` reads the plain image ELF and counts symbols, bytes and strings for 5 switches (talk over, echo canceller, encrypted link, serial tools, heap trace). Each off switch must show 0, 0, 0. Host packages are not covered by it | `guard` | `scripts/off-cost.sh:1-40`, `docs/dev/off-cost.md`, `docs/design/firmware-memory.md:71-77` | partial | none read-only on the unit. On the computer: `bash scripts/off-cost.sh` (reads one ELF, writes only to the screen when run without the redirect) |
| Heap marks: event `heap_mark` with `tag`, `up_s`, `int_free`, `int_min`, `int_big`. Every 15 seconds for the first 20 minutes of uptime (tag `t`), plus marks at the face kit and websocket steps; a second event with the task stack high-water marks. Compiled only with `CONFIG_MAIPAI_DEV_CAPTURE` (the `devcapture` and `devdebug` kinds) | `guard` | `fw:main/hal/maipai_heapmark.cc:22-60`, `fw:main/hal/maipai_heapmark.h`, `fw:main/hal/hal.cpp:89`, `host/maipai_body/app.py:1920` | partial | event `heap_mark` in the host log (`stackchan logs`); not a tool call |

## Known gaps

- `docs/design/firmware-memory.md:17-21` still states the old gate (steady 25 KB, lowest 15 KB, stack 1.5 KB). The numbers in `schema/memory-budget.json`, `fw-stress.py` and `docs/dev/gate-numbers.md` are 40,000, 24,000 and 1,024.
- `docs/design/foundation/80-test-and-bench-strategy.md` says every stack keeps 1,500 bytes. The scripts check 1,024.
- `docs/dev/systems/store.md` and `guard.md` list `store.worker`, `guard.safemode`, `guard.busy`, `guard.pressure` and `guard.beat` as designed. In `fw:main/hal/` only `maipai_beat.h` exists by name; no file is named for pressure, safe mode or busy.
- `scripts/off-cost.sh` covers 5 firmware switches. No script proves a host package costs nothing while off; only the `if enabled` branches in `config.py` and `app.py` do.
- The shipped image prints no memory line, so a field unit's gate is read only through `self.version.get` and `self.diag.run`.

## Unproven

- UNPROVEN: the 25 `placeholder` items in `schema/memory-budget.json` match the real cost on the unit. Deciding check: `python3 -c "import json;d=json.load(open('schema/memory-budget.json'));print([i['id'] for i in d['items'] if i['status']=='placeholder'])"`, then measure each with the bench train.
- UNPROVEN: the bench robot's `psram_min` stays above 6,000,000 over a full soak. Deciding check: `fw_link.memory()` field `psram_min` before and after `scripts/fw-stress.py` with `MAIPAI_LINK=1`.
- UNPROVEN: whether anything in the final tree calls `maipai_beat.h` (so whether `guard.beat` is built or only designed). Deciding check: `grep -rln maipai_beat /Users/jessetorres/esp/stackchan-rebuild/n1125g/firmware/main`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.version.get`: `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min`

## From the code

Everything below is read from the code on each run.

Unit tools (20): `self.assets.abort`, `self.assets.commit`, `self.assets.data`, `self.assets.install`, `self.assets.list`, `self.assets.remove`, `self.assets.swap`, `self.mood.rule`, `self.pack.begin`, `self.pack.commit`, `self.pack.data`, `self.pack.remove`, `self.pack.status`, `self.pantry.deny`, `self.pantry.heard`, `self.pantry.status`, `self.prefs.get`, `self.prefs.set`, `self.rest.get`, `self.rest.set`.

Build switches its patches add (7): `CONFIG_MAIPAI_ASSET_STORE`, `CONFIG_MAIPAI_ASSET_STORE_START`, `CONFIG_MAIPAI_FX`, `CONFIG_MAIPAI_MEMORY_LINE`, `CONFIG_MAIPAI_OPUS_STACK_PSRAM`, `CONFIG_MAIPAI_REST`, `CONFIG_MAIPAI_TOOLS_IN_PSRAM`.

Firmware files its patches touch (50; the number is how many patches): `firmware/main/Kconfig.projbuild` (7), `firmware/main/hal/maipai_assets.cc` (6), `firmware/main/hal/hal_mcp.cpp` (4), `firmware/main/hal/maipai_assets_core.h` (4), `firmware/main/hal/hal.cpp` (3), `firmware/main/hal/maipai_packs.cc` (3), `firmware/main/hal/maipai_pantry.cc` (3), `firmware/xiaozhi-esp32/main/audio/audio_service.cc` (3), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/main/hal/maipai_assets.h` (2), `firmware/main/hal/maipai_heapmark.cc` (2), `firmware/main/hal/maipai_mood.cc` (2), `firmware/main/hal/maipai_pack_core.h` (2), `firmware/main/hal/maipai_packcache_core.h` (2), `firmware/main/hal/maipai_packs.h` (2), `firmware/main/hal/maipai_pantry_core.h` (2), `firmware/sdkconfig.core.defaults` (2), `firmware/xiaozhi-esp32/main/protocols/websocket_protocol.cc` (2), `firmware/CMakeLists.txt` (1), `firmware/main/CMakeLists.txt` (1) and 30 more.

## Patches

30 of 650 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `TN05` | TN05-memory-gate-line | Kconfig.projbuild, system_info.cc |
| patch `TB02` | TB02-pack-loader-and-flash-cache | maipai_pack_core.h, maipai_packcache_core.h, maipai_packs.cc, maipai_packs.h and 2 more |
| patch `TA01` | TA01-prefs-store-and-tools | Kconfig.projbuild, hal_mcp.cpp, maipai_face.cc, maipai_fx.cc and 3 more |
| patch `TC02` | TC02-flash-reads-off-psram-stacks | maipai_listen.cc, maipai_tbprefs.cc |
| patch `FM04` | FM04-pack-boot-on-first-standby | hal.cpp, maipai_packboot_core.h, maipai_packs.cc, maipai_packs.h |
| patch `M02` | M02-opus-stack-in-psram | Kconfig.projbuild, audio_service.cc |
| patch `M03` | M03-tools-in-psram | Kconfig.projbuild, mcp_server.cc |
| patch `M04` | M04-trim-task-stacks | hal.cpp, sdkconfig.core.defaults, audio_service.cc, websocket_protocol.cc |
| patch `M05` | M05-settings-open-from-psram-stack | settings.cc |
| patch `FI04` | FI04-lvgl-task-stack-8k | stackchan_display.cc |
| patch `K10` | K10-pack-types-phrase-and-cache-format-2 | maipai_inflate.h, maipai_pack_core.h, maipai_packcache_core.h |
| patch `K13` | K13-pack-loader-consumers | maipai_filler.cc, maipai_packs.cc |
| patch `SF47` | SF47-lan-avatar-task-on-first-use | hal_ws_avatar.cpp |
| patch `SF89` | SF89-asset-store-core | maipai_assets_core.h |
| patch `SF90` | SF90-asset-store-on-the-unit | CMakeLists.txt, Kconfig.projbuild, hal_mcp.cpp, maipai_assets.cc and 1 more |
| patch `SF92` | SF92-pantry-core | maipai_pantry_core.h |
| patch `SF93` | SF93-pantry-on-the-unit | Kconfig.projbuild, hal_mcp.cpp, maipai_pantry.cc, maipai_pantry.h |
| patch `SF120` | SF120-asset-store-first-scan-on-its-own-task | maipai_assets.cc, maipai_assets_core.h |
| patch `SF122` | SF122-asset-store-writes-on-a-big-stack | maipai_assets.cc, maipai_assets.h, maipai_pantry.cc |
| patch `SF125` | SF125-pantry-kind-byte-matches-the-host | maipai_assets.cc, maipai_lines.cc, maipai_pantry.cc, maipai_pantry_core.h and 1 more |
| patch `SF170` | SF170-face-kit-asset-kind | maipai_assets_core.h |
| patch `SF173` | SF173-install-memory-logs | maipai_assets.cc |
| patch `SF196` | SF196-assets-one-stack | maipai_assets.cc, maipai_assets_core.h |
| patch `SF232` | SF232-heap-marks | hal.cpp, maipai_heapmark.cc, maipai_heapmark.h, audio_service.cc |
| patch `SF234` | SF234-heap-marks-websocket | websocket_protocol.cc |
| patch `SF237` | SF237-task-stack-marks | maipai_heapmark.cc |
| patch `DT01` | DT01-keep-c-streams-and-locale-out-of-the-image | CMakeLists.txt, app_avatar.cpp, afe_audio_engine.cc |
| patch `M02` | M02-mood-rule-from-hub | maipai_mood.cc, maipai_mood.h, maipai_mood_core.h |
| patch `SL01` | SL01-sleep-face-on-the-unit | Kconfig.projbuild, hal_bridge.h, stackchan.cc, stackchan_display.cc and 6 more |
| patch `HP01` | HP01-tool-table-in-psram | hal_mcp.cpp |

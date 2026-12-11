# How it works: Diagnostics and logs

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `diagnostics`. Systems: `diag`, `bus`. Status: partial. Checked against the code of 2026-11-25.

Three read paths tell you what the robot is doing. `self.diag.run` runs five fixed self-checks and answers one plain-text page. It runs only while the robot is idle and holds no network names, keys or addresses. `self.logs.read` returns the last lines from a 48 KB log ring in PSRAM, in 1.4 KB answers; it exists only in development images. Device events (`wake_seen`, `move_src`, `boot`, `firmware_update_*`) go into a queue of 16 that the host drains with `self.robot.get_events`. The host turns each event into a `unit ...` log line on the host. `self.system.crash_info` gives the last crash summary until the next restart.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Self-check list (DG01): a table of up to 24 checks, a run refused while busy, the worst level as the report | `diag.checks` | `fw:main/hal/maipai_diag_core.h`, `host/tests/firmware/diag_core_test.c` | shipped | `self.diag.run` field `worst` (`ok`, `warn` or `FAIL`). |
| Support bundle (DG02): `build`, `uptime`, one overall line, one line per check, cut with `[cut]` if the 1024-byte page fills | `diag.bundle` | `fw:main/hal/maipai_diag_bundle.h`, `host/tests/firmware/diag_bundle_test.c` | shipped | `self.diag.run` field `text`. |
| `self.diag.run` (DG03): see the next section | `diag.checks`, `diag.bundle` | `fw:main/hal/maipai_diag.cc:115`, `fw:main/hal/hal_mcp.cpp:870` | shipped | `self.diag.run` answers `{ok,worst,text}`; busy answers `{ok:false,error:"A turn is going..."}`. |
| Reset reason check (RR01) and boot lines | `diag.checks` | `fw:main/hal/maipai_resetdiag_core.h`, `fw:main/hal/maipai_diag.cc:88`, `fw:main/hal/hal.cpp:71`, `fw:main/hal/maipai_heal.cc:393` | shipped | `self.diag.run` line `boot.reset ...`; `self.logs.read` lines `MAIPAI-BOOT: reset reason NAME (N) at N ms` and `HealGuard: boot: "reason":N,"reason_name":"..."`; `self.version.get` field `reset_reason`. |
| Dev log ring and `self.logs.read` (FM07) | `bus.logring` | `fw:main/hal/maipai_logring.cc:42`, `fw:main/hal/maipai_logring_core.h:96`, `fw:main/hal/hal.cpp:50`, `host/tests/firmware/logring_core_test.c`, `host/tests/test_dev_logs.py` | shipped (dev images only; build switch `CONFIG_MAIPAI_DEV_LOGS`) | `self.logs.read {from:0, lines:200}` answers `{ok,start,next,end,lost,text}`; ask again from `next` until `next` equals `end`. |
| Device events and the lines other areas use as proof: `wake_seen`, `move_src` | `bus.events` (senders: `hear.wake`, the motion limit file) | `fw:main/hal/hal_mcp.cpp:91`, `fw:xiaozhi-esp32/main/application.cc:1106`, `fw:main/hal/maipai_motion_limit.cc:170`, `host/maipai_body/app.py:1935`, `host/tests/test_wake_seen_log.py` | shipped | `move_src`: `self.logs.read` line `MAIPAI-MOTION: servo move from dance` or `idle`. `wake_seen`: no unit log line; it is an event, seen as the host log line `unit wake seen`. |
| Crash summary (`self.system.crash_info`) and heap sweep (DBG01) | `guard.crash` (read here), `bus.heapmarks` | `fw:main/hal/maipai_crash.cc:82`, `fw:main/hal/maipai_heap_sweep.cc`, `fw:main/hal/hal.cpp:90` | shipped (sweep: `devdebug` kind only) | `self.system.crash_info` answers `{ok,crash}` with `crash` null after a normal start. Sweep: `self.logs.read` line `MAIPAI-HEAPSWEEP: heap sweep ok (15 sweeps)` about every 300 s. |

## What `self.diag.run` does

It only reads. It refuses unless the device state is idle, with the error "A turn is going. Wait until the unit is idle, then run the self-check again." (any state other than idle counts, not only a spoken turn). It writes nothing to flash, sends nothing on the network and moves nothing. It keeps two small things in RAM: a static 1024-byte page and the path-policy state of the `net.path` check. The tool is built when `CONFIG_MAIPAI_VERSION` is on, which `sdkconfig.core.defaults` sets. The five checks run in this order:

| Check | Reads | Levels |
|---|---|---|
| `mem.internal` | largest free internal block | `FAIL` under 8 KB, `warn` under 24 KB |
| `mem.psram` | free PSRAM | `FAIL` under 256 KB, `warn` under 1 MB |
| `ota.image` | the running slot's update state | `warn` while the new image is not confirmed or the state is unknown; the text names a debug image |
| `net.path` | Wi-Fi joined, private network ready | `FAIL` with no network, `warn` on the private network, `ok` on the home network |
| `boot.reset` | last reset reason, persistent boot number | `ok` for a normal restart, `warn` for power loss after the first boot, `FAIL` for panic, watchdog, brownout, power glitch, CPU lockup |

## Known gaps

- `docs/design/foundation/60-logging-and-safeguards.md` lists `self.logs.level`, `safe_mode`, the `mem` event, `self.system.coredump_read` and `events.def`. None is in the firmware tree (no match under `fw:main` or `fw:xiaozhi-esp32/main`). It says the unit queues 32 events; `fw:main/hal/hal_mcp.cpp:94` keeps 16.
- The same doc lists `boot` fields `elf`, `fw_build`, `layer`. The code sends `reason`, `reason_name`, `last_task`, `boot_n`, `heal_n`, `heal_hold`, `heal_why` (`fw:main/hal/maipai_heal.cc:389`).
- `docs/dev/systems/diag.md` lists a `health` event. No code sends it (`device_events_push("health"` has no match).
- `self.robot.get_events` returns and clears the queue (`fw:main/hal/hal_mcp.cpp:971`). A read by hand steals events from the host, and it is not on the lab host's allowed list.
- The log ring is RAM only and drops a line when its lock is busy. Old boot lines are overwritten on a long run (`lost` is 1 then). After a rollback the ring holds the old image's lines.

## Unproven

- UNPROVEN: the current `self.diag.run` answer on the bench robot has five check lines. Deciding check: `self.diag.run`, count the lines in `text` that start with `mem.`, `ota.`, `net.` or `boot.`.
- UNPROVEN: the bench image 12524 carries `self.logs.read`. The built tree has `CONFIG_MAIPAI_DEV_LOGS=y` for build 12525 (`fw:sdkconfig.fnofont`); the bench robot runs 12524. Deciding check: `self.logs.read {from:0, lines:20}` answers `ok` rather than an unknown tool.
- UNPROVEN: `wake_seen` shows up as a host log line `unit wake seen` on a real wake. Deciding check: say the wake word near the robot and read the host log for `unit wake seen`.

## From the code

Everything below is read from the code on each run.

Unit tools (3): `self.diag.run`, `self.logs.read`, `self.version.get`.

Build switches its patches add (2): `CONFIG_MAIPAI_DEV_LOGS`, `CONFIG_MAIPAI_VERSION`.

Self-checks the patches register (5): `mem.internal` (DG03), `mem.psram` (DG03), `ota.image` (DG03), `net.path` (NR02), `boot.reset` (RR01).

Firmware files its patches touch (22; the number is how many patches): `firmware/main/hal/hal_mcp.cpp` (5), `firmware/main/hal/maipai_version.cc` (3), `firmware/main/hal/maipai_version_core.h` (3), `firmware/main/Kconfig.projbuild` (2), `firmware/main/hal/maipai_more.cc` (2), `firmware/main/hal/hal.cpp` (1), `firmware/main/hal/maipai_diag.cc` (1), `firmware/main/hal/maipai_diag.h` (1), `firmware/main/hal/maipai_diag_bundle.h` (1), `firmware/main/hal/maipai_diag_core.h` (1), `firmware/main/hal/maipai_face.cc` (1), `firmware/main/hal/maipai_heap_sweep.cc` (1), `firmware/main/hal/maipai_heap_sweep.h` (1), `firmware/main/hal/maipai_image_kind_core.h` (1), `firmware/main/hal/maipai_logring.cc` (1), `firmware/main/hal/maipai_logring.h` (1), `firmware/main/hal/maipai_logring_core.h` (1), `firmware/main/hal/maipai_style_assets.cc` (1), `firmware/main/hal/maipai_style_assets.h` (1), `firmware/main/hal/maipai_version.h` (1) and 2 more.

## Patches

11 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `U05` | U05-version-screen | Kconfig.projbuild, hal_mcp.cpp, maipai_more.cc, maipai_version.cc and 3 more |
| patch `SF69` | SF69-project-name-and-affiliation-notice | maipai_more.cc, maipai_version_core.h |
| patch `SF126` | SF126-image-kind-and-installed-recipes-in-the-answers | maipai_face.cc, maipai_image_kind_core.h, maipai_style_assets.cc, maipai_style_assets.h and 1 more |
| patch `SF169` | SF169-psram-largest-block-in-version | maipai_version.cc, maipai_version_core.h |
| patch `SF179` | SF179-log-heap-around-tool-registrations | hal_mcp.cpp |
| patch `FM07` | FM07-dev-log-ring | Kconfig.projbuild, hal.cpp, hal_mcp.cpp, maipai_logring.cc and 2 more |
| patch `DBG01` | DBG01-heap-sweep | hal_mcp.cpp, maipai_heap_sweep.cc, maipai_heap_sweep.h |
| patch `DG01` | DG01-diag-check-list-core | maipai_diag_core.h |
| patch `DG02` | DG02-diag-support-bundle-core | maipai_diag_bundle.h |
| patch `DG03` | DG03-diag-run-tool | hal_mcp.cpp, maipai_diag.cc, maipai_diag.h |
| patch `SF291` | SF291-stuck-task-reboots-the-unit | sdkconfig.defaults |

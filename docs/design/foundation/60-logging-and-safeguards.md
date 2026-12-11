# 60 Logging and safeguards

Placement: unit firmware layer 1 (foundation), plus the host's event log and crash decoder. Verdict: PORT the parts (all built), REBUILD the shape: one logging module, one event table, one memory report, and safeguards that are checked by scripts instead of remembered.

Ported patches: Z01 (boot event names the crash), FM02 (flash core dump), SF200 (crash summary in the hello), SF218 (dump reported after any reset), SF11 (release erases the dump after reporting), FM07 (dev log ring), SF232 and SF237 (heap and stack marks), M01 (memory line), R02 and R04 (restart guard with back off), SF49 (task supervisor), SF56 (heal window in the version), WD01 (wake_seen), T03 (wake self-test), SF12 (listen_ended), FM05 and TC02 (flash rule for PSRAM stacks, `scripts/psram-stack-lint.py`), SF83 (core guards).

## The evidence this design answers

11 panics from 2026-11-20 to 2026-11-23 (`boot reason=4` in the lab host log). Eight sent a crash line; the 2026-11-23 decode found at least three kinds:

| Crash | Count | Where |
|---|---|---|
| A. Bad pointer in the screen bus lock, inside the bus interrupt while core 0 was idle | 2 (11-22 13:18, 11-23 10:17) | `spi_bus_lock.c:571` from `spi_master.c:1087` |
| B. Flash cache pause check failed in `kit_compose` | 2 (11-20 15:04, 15:05) | `cache_utils.c` |
| C. A "must not fail" call failed inside a timer callback | 1 (11-21 08:36) | timer task |
| D. Failed check on main, caller not decoded | 1 (11-21 00:14) | app code |
| E. Bad pointer in app code, not decoded | 2 (11-20 12:53, 11-21 04:58) | network, main |

The line of our code behind A, D and E is not known, because no build kept its ELF by build id. That is the first gap.

## One logging layer

- **Levels.** ERROR (something failed and the person may notice), WARN (a guard acted, or a limit was reached), INFO (one line per state change), DEBUG (dev images, one module at a time through `self.logs.level {tag, level}`). Release images compile stock code at WARN and ours at INFO.
- **Hot path stays quiet.** No log line per audio frame, per drawn frame or per servo step; one summary line per turn and per minute. No log, flash or NVS write between wake and the end of the reply.
- **Sinks.** Serial console always. Dev images add the 48 KB PSRAM ring (FM07, `self.logs.read`); release images have no ring and no tool (off costs no memory). A line is dropped, never waited for, when the ring is busy.
- **Events to the host.** One table, `firmware/src/foundation/events.def`: name, fields, the layer that sends it, maximum size (the event extra is 200 characters). The unit queues up to 32 events and reports how many it dropped; the host drains them with `self.robot.get_events` (every 0.5 s) and writes one log line per event in a fixed `unit <kind>:` form. A check fails on a `device_events_push("name"` whose name is not in the table.

| Event | Fields | Sent when |
|---|---|---|
| `boot` | `reason`, `reason_name`, `last_task` (`name@core+uptime`), `heal_n`, `elf`, `fw_build`, `layer` | every boot |
| `boot_core` | task, pc, cause, first 4 return addresses | after a crash reset, a core dump is valid |
| `mem` (new, all images) | `int_free`, `int_min`, `int_big`, `psram_min`, lowest stack free and its task | every 60 s, and at once when a floor is crossed |
| `heap_mark`, `task_stacks` | as SF232 and SF237 | dev images |
| `wake_seen` | `state`, `word`, `accepted`, `why` (`muted`, `locked`, `no_protocol`, `barge_first_hit`), `since_ms`, `fed`, `fetched` | every wake detection (WD01) |
| `wake_selftest` | `result` (`alive`, `no_audio`, `no_fetch`, `skipped`), `fed`, `fetched`, `repaired` | on the host's request (T03), minutely in the lab |
| `listen_ended` | `held_s`, `why` (`silence`, `cap`, `no_audio`) | the unit ended a listen (SF12, see 70) |
| `safe_mode` | `panics`, `window_s`, last crash summary | entering safe mode (below) |
| `firmware_update_*` | see 40 | updates |

## Crash dump with a matching build id

1. Every build saves ELF, map and `sdkconfig` to `~/stackchan-builds/<elf>/` (U40-1). `elf` is the first 9 hex of the ELF SHA-256, reported by `self.version.get`, the hello and every crash summary.
2. After a panic or watchdog reset the unit sends `boot` and `boot_core`; `self.system.crash_info` (SF200) gives the summary with up to 16 return addresses (raised from 4; the tool answer has room, the event does not).
3. **New: the host decodes by itself.** On `boot_core` the host finds `~/stackchan-builds/<elf>/`, runs the toolchain's address-to-line tool and writes `~/stackchan-models/hostdata-lab/crashes/<date>-<elf>.txt` plus one log line: `unit crash: <cause> in <function> (<file>:<line>) task <task>`. With no ELF it writes "No debug file for build <elf>; the crash cannot be decoded. Keep the build store." and keeps the raw addresses.
4. **New: the full dump without a cable.** Dev images answer `self.system.coredump_read {offset, len}` (4 KB pieces of the 64 KB partition), so `scripts/fw-coredump.py --link` decodes every task's stack. No esptool, no reset (the stuck-boot hazard in 40).
5. Release images erase the dump after the summary reached the host (SF11). The summary survives a rollback (SF218), so the old image reports the new image's crash.

## Memory and stack rules

Floors (the memory gate of the overview, one definition): internal free median at least 40 KB and never under 24 KB; largest internal block at least 24 KB; PSRAM low above 6 MB; every one of our task stacks at least 1,500 bytes unused. Measured since 2026-11-20 (2,121 reports): internal low 17 KB, largest block low 21.5 KB, main task stack low 604 bytes, network receive task 864 bytes. Those fail today; phase 2 fixes them before extras return.

- Stack canary and the chip's hardware stack guard on in every image (`CONFIG_FREERTOS_CHECK_STACKOVERFLOW_CANARY`, `CONFIG_ESP_SYSTEM_HW_STACK_GUARD`).
- `-fstack-usage` on our source; `scripts/stack-frame-check.py` fails when one function's frame is over a quarter of the stack of any task that calls it by name (SF122: an 8,208 byte frame ran on a 6 KB main stack).
- A task whose stack is in PSRAM never reaches flash (lint stays in `check.sh`; the flash function list gains the asset store, settings and kit readers, the path the lint missed before SF172).

## Safeguards

- **Watchdogs.** Stock task and interrupt watchdogs stay on. Our stall watch (R02) ticks the main loop every second. The supervisor (SF49, a one-second timer) gives every long-running task a beat: no beat for 3 minutes closes the task's socket, then replaces the task, then restarts the robot with `watchdog:<task>`. A new task that is not registered fails the check script.
- **Restart guard.** R04: three self restarts at once, then 5, 10, 20, at most 30 minutes apart. Counts self restarts only.
- **Panic counter and safe mode (new).** A small record in RTC memory and NVS counts panic and watchdog resets that came within 10 minutes of boot. Three in 30 minutes: the next boot starts layers 0 to 2, the timers and touch of layer 3, and a still face drawn by the screen owner (no servos, no animation, no camera, no kit faces, nothing of layer 5), shows "I restarted three times, so I am running in safe mode. Your computer has the details.", and sends `safe_mode`. It leaves safe mode after 2 hours without a panic, or when the host calls `self.system.safe_mode {"off": true}`. A rollback is for a new image in its trial; safe mode is for an image already kept.
- **Heap poisoning in debug images.** A `debug` image kind sets `CONFIG_HEAP_POISONING_COMPREHENSIVE` and checks heap integrity every 10 s from the supervisor timer; it runs soaks only (slower, more RAM). Dev images use light poisoning. Release images none.
- **Screen bus rule.** One screen owner task (layer 1, Display and touch) does every screen bus call and draws the covers and the still face with layer 4 off (owner 2 in the decision). A queued bus transaction's descriptor lives until its result is fetched, never on a stack that returns first. No other file includes the display driver header (check script). Dev images assert the caller is the owner task.
- **Flash and cache rule.** One storage worker with an internal RAM stack does every flash write, erase, NVS write and partition read (owner 3). Interrupt code that can run while the cache is paused is in IRAM with its data in internal RAM.
- **Timer callback rule.** Timer callbacks do not block, allocate, touch flash or call a "must not fail" macro; they post work to an owner task. `scripts/error-check-ban.py` fails on `ESP_ERROR_CHECK(` in our source outside a short list of boot init functions.

## Which safeguard would have caught each crash

| Crash | Caught before landing by | Caught or contained on the robot by |
|---|---|---|
| A screen bus lock | screen owner check (a second caller fails the build); descriptor rule | owner assert in dev images names the second caller; comprehensive poisoning turns a freed descriptor into a decodable stop at the writer; decode gives the line |
| B cache pause in `kit_compose` | PSRAM stack lint with the wider flash function list | storage worker removes the class; safe mode stops a compose loop (two panics a minute apart on 11-20) |
| C timer must not fail | error-check ban | supervisor and decode name the call |
| D failed check on main | error-check ban (if it was ours) | decode from the build store |
| E bad pointers | stack canary, hardware stack guard | debug soak with poisoning; decode |

## Lane units (each 1 to 6 files with a test that fails first)

| Unit | Files | Failing test first |
|---|---|---|
| U60-1 host crash decoder | `host/maipai_body/crash_decode.py`, app hook | `host/tests/test_crash_decode.py`: a fake address tool and a fake store give the decoded line; a missing ELF gives the plain sentence |
| U60-2 error-check ban | `scripts/error-check-ban.py`, `check.sh` line | test: a fixture with the macro in a timer callback fails, boot init passes |
| U60-3 screen owner check | `scripts/screen-owner-check.py` | test: a second file calling the display driver fails |
| U60-4 safe mode rule | `maipai_safemode_core.h` | `safemode_core_test.c`: 3 early panics in 30 min enter; 2 h clean leaves; software restarts never count |
| U60-5 memory floor events | `maipai_memreport_core.h` | C test: a sample under a floor makes one `mem` event at once, not one per sample |
| U60-6 event table check | `events.def`, `scripts/event-table-check.py` | test: an unknown event name fails |
| U60-7 lint flash list | `scripts/psram-stack-lint.py` | `test_psram_stack_lint.py`: the pre-SF172 `kit_compose` path is found |
| U60-8 dump over the link | dump tool (dev), `scripts/fw-coredump.py` | host test: pieces join to the partition bytes; release build has no tool string |

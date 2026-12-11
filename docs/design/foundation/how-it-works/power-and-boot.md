# How it works: Power and boot

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `power-and-boot`. Systems: `power`, `guard`. Status: partial. Checked against the code of 2026-11-25.

At power-on the app starts the board, reads why it restarted, reads the crash summary, counts the boot, then starts the touch strip, lights, motion sensor, servos and screen. A task that watches the main loop asks for a restart if the loop stops for 30 s. A supervisor watches the hub reconnect task in three steps. The restart guard lets 3 self-chosen restarts through each hour, then makes each wait longer. A panic or watchdog reset is never held back or counted. After a crash the unit keeps a short summary for `self.system.crash_info`. There is no safe mode in the firmware; the design exists only as a document. Idle sleep changes nothing on screen. The idle timers only count while the hub link is down, and then an idle unit on battery powers itself off.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Boot order: NVS, log ring, reset reason line, interrupted reset resume, update trial arm, board and display, setup screen, MCP tools, crash summary, boot event, then touch strip, IO expander (ring), clock, IMU, servos, LVGL; then timers, lock, roam, update task, servo task, voice app, privacy bits | `guard.heal` | `fw:main/main.cpp:14`, `fw:main/hal/hal.cpp:39`, `fw:main/hal/hal.cpp:90`, `fw:main/hal/hal.cpp:266` | shipped | `self.logs.read` lines in order: `reset reason POWERON (1) at N ms` (tag `MAIPAI-BOOT`), `last crash: {...}` (tag `maipai_crash`, only after a crash) |
| Reset reason (RR01, SF182, Z01, Z02, Z03): four views. `self.version.get` field `reset_reason` is one of `power_on`, `software`, `panic`, `task_watchdog`, `other`. The `boot` event has `reason_name` (poweron, software, panic, int_wdt, task_wdt, wdt, brownout and more) and `last_task`. After a crash it also has `note` (Z02): the last icon hook or wake hit, as `code@seconds` (1 banner kick, 2 wake hit, 16 plus n for hear or speak event n). `self.diag.run` has a check `boot.reset`. A saved boot number rises once per boot and shows as `boot_n` in the `boot` event and `boot N` in the check | `guard.heal` | `fw:main/hal/maipai_version.cc:135`, `fw:main/hal/maipai_heal.cc:68`, `fw:main/hal/maipai_resetdiag_core.h:7`, `fw:main/hal/maipai_diag.cc:89`, `fw:main/hal/maipai_heal.cc:353`, `fw:main/hal/maipai_resetdiag_core.h:49` | shipped | `self.version.get` field `reset_reason`; `self.diag.run` field `text`, line `boot.reset <level> last restart: ...` |
| Restart guard: 3 self-chosen restarts an hour go at once; later ones wait for a run time of 300, 600, 1200 and then 1800 s since the last restart. Reasons: `host` (system reboot command), `stall`, `ws_stuck`, `watchdog:<task>`. A panic or watchdog reset is not chosen, not counted, never held back | `guard.heal` | `fw:main/hal/maipai_heal_core.h:17`, `fw:main/hal/maipai_heal.cc:185`, `fw:xiaozhi-esp32/main/application.cc:872`, `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:422` | shipped | `self.version.get` fields `self_restarts_this_hour`, `self_restart_held`, `self_restart_wait_s`, `heal_window_s_left`, `heal_boot_why`; `self.logs.read` line `restarting (<why>): self-restart N of 3 this hour` (tag `HealGuard`) |
| Main loop watch: the motion task checks every 100 ms that the main loop ticked (once a second); 30 s without a tick asks for a `stall` restart, again every 60 s while it lasts, and logs every task once | `guard.heal` | `fw:main/hal/maipai_heal.cc:310`, `fw:main/hal/hal_imu.cpp:78`, `fw:xiaozhi-esp32/main/application.cc:352` | shipped | `self.logs.read` line `main loop stalled for N s: asking for a self-restart` (tag `HealGuard`) |
| Task supervisor: the hub reconnect task must beat within 180 s; then its socket is closed, then the task is replaced, then the unit restarts through the guard. Up to 8 tasks fit; only the reconnect task is registered | `guard.supervisor` | `fw:main/hal/maipai_super_core.h:76`, `fw:main/hal/maipai_super.cc:25`, `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:80` | shipped | `self.version.get` field `watchdog`; `self.logs.read` line `task ws_reconnect did not report in time: kicking it` (tag `MaipaiSuper`) |
| Chip watchdogs: task watchdog 10 s (both idle tasks), interrupt watchdog 800 ms (both cores), brownout detect at level 7, panic prints and reboots at once | `guard.heal` | `fw:sdkconfig.fnofont:2955`, `fw:sdkconfig.fnofont:2961`, `fw:sdkconfig.fnofont:2563`, `fw:sdkconfig.fnofont:2923` | shipped | `self.version.get` field `reset_reason` (`task_watchdog` for the task watchdog; `int_wdt` and `brownout` show as `other`) |
| Crash info: after a panic, watchdog or brownout the unit builds a summary (reason, task, pc, cause, vaddr, sha, backtrace) from the flash core dump, keeps it in RAM until the next restart, and sends `boot_core`. A release image erases the dump after that | `guard.crash` | `fw:main/hal/maipai_crash.cc:39`, `fw:main/hal/maipai_crash_core.h:14`, `fw:main/hal/maipai_heal.cc:402`, `fw:sdkconfig.fnofont:3345` | shipped | `self.system.crash_info` answers `{"ok":true,"crash":null}` after a normal start, else `crash` with `reason`, `task`, `pc`, `sha`, `bt` |
| Heap numbers: free, lowest and largest block of internal RAM and PSRAM; a log line after the tools register. Timed heap marks and stack marks exist only in dev capture images | `bus.heapmarks` | `fw:main/hal/maipai_version.cc:85`, `fw:main/hal/hal_mcp.cpp:322`, `fw:main/hal/maipai_heapmark.cc:1` | partial | `self.version.get` fields `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min`, `psram_big`, `uptime_s`. The heap mark tools are absent from the nofont image (`CONFIG_MAIPAI_DEV_CAPTURE` is not set) |
| Idle sleep and power off: the timer counts a second only when the unit is idle, audio is idle and the hub websocket is not open; an open persistent websocket resets the count every second. After 300 s the sleep callback runs and changes nothing on screen; at the saved idle shutdown time (default 600 s) the unit powers off, only while discharging. The host also calls `self.power.keep_awake` about once a minute | `power.keepawake` | `fw:main/hal/board/stackchan.cc:482`, `fw:xiaozhi-esp32/main/boards/common/power_save_timer.cc:60`, `fw:xiaozhi-esp32/main/application.cc:1579`, `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:154`, `fw:main/hal/hal_mcp.cpp:789` | shipped | `self.logs.read` line `Init power save timer: sleep=300 s, shutdown=N s, allow_shutdown_when_charging=N` (tag `M5Stack-StackChan-Board`) |
| Safe mode: three early panics in 30 minutes would hold the unit in a safe state | `guard.safemode` | `docs/design/foundation/60-logging-and-safeguards.md:60` | design | none read-only: no firmware file or event exists for it |

## Known gaps

- Safe mode, the busy list, memory pressure and task beats are design only. `docs/dev/systems/guard.md` marks them "designed"; no `maipai_safemode*` file is in the firmware tree (`fw:main/hal/`). Boot-loop protection today is the restart guard, the first-boot trial of a wireless update (rollback after 2 crashes, `fw:main/hal/maipai_update_core.h:26`) and the PSRAM stack rule (patch FM05).
- `self.version.get` shows `reset_reason` `other` for an interrupt watchdog, a plain watchdog and a brownout (`fw:main/hal/maipai_version.cc:135`). The `boot` event and `self.system.crash_info` name them.
- `self.system.restart`, `self.system.park_camera` and the heap mark tools are dev capture only (`fw:main/hal/maipai_capture.cc:2`). The shipped image has no tool that restarts the unit; the host restarts it with the websocket `reboot` command, which goes through the guard.
- The unit's "sleep" at 300 s has no visible or power effect, and with the hub link up it never starts. `PowerSaveTimer` is built with a CPU frequency of -1 and `Display::SetPowerSaveMode` is a log line (`fw:xiaozhi-esp32/main/display/display.cc:51`).
- `docs/design/foundation/systems.json` lists `safe_mode`, `heap_mark`, `pressure` events for `guard`. Only `boot`, `boot_core`, `heal`, `watchdog` and (dev only) `heap_mark` are pushed (`fw:main/hal/maipai_heal.cc:393`, `fw:main/hal/maipai_super.cc:41`).

## Unproven

- UNPROVEN: that a self-restart on the bench unit is counted in `self_restarts_this_hour` after a host `reboot`. Read in code (`fw:main/hal/maipai_heal.cc:217`). Deciding check: `self.version.get` before and after a `reboot` command; expect the field to rise by 1 and `heal_boot_why` to read `host`.
- UNPROVEN: that the idle timers never advance while the hub link is up. The code resets the count whenever `IsAudioChannelOpened()` is true (`fw:xiaozhi-esp32/main/application.cc:1579`) and the build has `CONFIG_STACKCHAN_PERSISTENT_WEBSOCKET=y` (`fw:sdkconfig.fnofont:972`), but no run was read. Deciding check: leave the unit idle on battery with the hub up for 12 minutes and read `self.version.get` field `uptime_s`; it must not reset.
- UNPROVEN: the real value of the saved idle shutdown time on the unit. Deciding check: `self.logs.read` after boot, line `Init power save timer: sleep=300 s, shutdown=N s`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.version.get`: `reset_reason`, `uptime_s`, `self_restarts_this_hour`, `self_restart_held`, `heal_boot_why`
- `self.system.crash_info`: `crash`

## From the code

Everything below is read from the code on each run.

Unit tools (2): `self.system.crash_ack`, `self.system.crash_info`.

Build switches its patches add (1): `CONFIG_MAIPAI_RESET_ON_DEVICE`.

Firmware files its patches touch (47; the number is how many patches): `firmware/main/hal/maipai_heal.cc` (11), `firmware/main/hal/hal.cpp` (5), `firmware/main/CMakeLists.txt` (3), `firmware/main/hal/board/stackchan_display.cc` (3), `firmware/main/hal/maipai_crash.cc` (3), `firmware/main/hal/maipai_heal.h` (3), `firmware/main/hal/maipai_banner.cc` (2), `firmware/main/hal/maipai_filler.cc` (2), `firmware/main/hal/maipai_guard.cc` (2), `firmware/main/hal/maipai_listen.cc` (2), `firmware/main/hal/maipai_resetdiag_core.h` (2), `firmware/main/hal/maipai_sounds.cc` (2), `firmware/main/hal/maipai_version.cc` (2), `firmware/xiaozhi-esp32/main/application.cc` (2), `firmware/xiaozhi-esp32/main/boards/common/i2c_device.cc` (2), `firmware/xiaozhi-esp32/main/protocols/websocket_protocol.cc` (2), `firmware/main/Kconfig.projbuild` (1), `firmware/main/hal/board/hal_bridge.h` (1), `firmware/main/hal/board/stackchan.cc` (1), `firmware/main/hal/board/stackchan_display.h` (1) and 27 more.

## Patches

23 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `097` | 097-remove-mooncake-apps | CMakeLists.txt, hal.cpp, main.cpp |
| patch `R01` | R01-reset-on-device | Kconfig.projbuild, stackchan_display.cc, stackchan_display.h, hal.cpp and 3 more |
| patch `R02` | R02-restart-guard-and-crash-fixes | hal.cpp, hal_imu.cpp, maipai_heal.cc, maipai_heal.h and 2 more |
| patch `R04` | R04-restart-guard-back-off | maipai_heal.cc, maipai_heal_core.h |
| patch `Z01` | Z01-boot-event-names-the-crash | maipai_heal.cc |
| patch `TC03` | TC03-boot-internal-ram | maipai_filler.cc, maipai_fx.cc, maipai_listen.cc, maipai_packs.cc and 1 more |
| patch `FM02` | FM02-flash-core-dump | CMakeLists.txt, maipai_heal.cc, sdkconfig.core.defaults |
| patch `FM05` | FM05-flash-rule-for-psram-stacks | maipai_privacy.cpp, maipai_sounds.cc, maipai_stackrule.h |
| patch `SF04` | SF04-restart-deadline-and-body-lock | maipai_heal.cc, motion.cpp, motion.h |
| patch `SF11` | SF11-core-dump-find-timer-filler-leaks | maipai_banner.cc, maipai_filler.cc, maipai_heal.cc, maipai_pages.cc and 1 more |
| patch `SF46` | SF46-silent-boot | maipai_boottone_core.h, application.cc, audio_codec.cc |
| patch `SF56` | SF56-heal-window-and-wait-in-self-version | maipai_heal.cc, maipai_heal.h, maipai_version.cc |
| patch `SF182` | SF182-boot-reset-and-websocket-lines | hal.cpp, websocket_protocol.cc |
| patch `SF200` | SF200-remote-crash-info | hal.cpp, hal_mcp.cpp, maipai_crash.cc, maipai_crash.h and 2 more |
| patch `SF218` | SF218-report-dump-any-reset | maipai_crash.cc, maipai_version.cc |
| patch `SF233` | SF233-i2c-write-retries | i2c_device.cc |
| patch `RR01` | RR01-reset-reason-check | maipai_diag.cc, maipai_diag_core.h, maipai_heal.cc, maipai_heal.h and 1 more |
| patch `Z02` | Z02-crash-note-names-the-last-hook | maipai_banner.cc, maipai_heal.cc, maipai_listen.cc, maipai_note.h and 1 more |
| patch `Z03` | Z03-boot-core-names-the-address | maipai_heal.cc |
| patch `Z04` | Z04-core-dump-kept-until-the-host-acks | maipai_crash.cc, maipai_heal.cc |
| patch `EC02` | EC02-power-key-goodbye-blank-and-update-ring | hal_bridge.h, stackchan.cc, stackchan_display.cc, maipai_daily.cc |
| patch `SF293` | SF293-assert-reboots-and-memory-emergency-guard | CMakeLists.txt, stackchan_display.cc, maipai_guard.cc, maipai_guard.h and 2 more |
| patch `SF294` | SF294-crash-boot-restart-once-and-flush-unstick | maipai_guard.cc |

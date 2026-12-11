# How it works: Battery and charging

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `battery-and-charging`. Systems: `power`. Status: shipped. Checked against the code of 2026-11-25.

The AXP2101 power chip reports two things: a charge percent (fuel gauge) and a direction (charging, discharging or standby). The board code reads both once a second and keeps the last good values. Everything else asks that copy. The low battery ladder runs on the same one-second tick (20, 10 and 5 percent), shows words and an amber light, and at 5 percent powers the unit off. A cable in re-arms every step. Other parts hold features back on their own battery rules: the movement limiter, dances, music, firmware update and the face look. The host keeps a second ladder (20, 15, 10, 5). There is no battery current reading, so drain is estimated from the level over time.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Reader: AXP2101 status register 0x01 (direction in bits 6 and 5, charge state in bits 2 to 0) and gauge register 0xA4, polled every 1000 ms; a failed read keeps the old value and logs at most every 10 s | `power.battery` | `fw:main/hal/board/stackchan.cc:177`, `fw:main/hal/board/stackchan.cc:199`, `fw:main/hal/board/stackchan.cc:377`, `fw:main/hal/board/stackchan.cc:425` | shipped | `self.logs.read` line `AXP2101 read failed: status=..., level=...` and `AXP2101 reads recovered after N failure(s)` (tag `M5Stack-StackChan-Board`) |
| State rules: charging when direction is 1, `on_cable` when charging or not discharging, level 100 when no good read exists yet | `power.battery` | `fw:main/hal/board/stackchan.cc:909`, `fw:main/hal/board/stackchan.cc:896`, `fw:main/hal/hal.cpp:323` | shipped | `self.motion.status` fields `battery` (percent, -1 unknown), `usb` (cable) |
| Charger: constant current set to 700 mA at start | `power.battery` | `fw:main/hal/board/stackchan.cc:118` | shipped | `self.logs.read` line `Set charge current success` (tag `M5Stack-StackChan-Board`) |
| Low battery ladder: 20 percent a chirp, 10 percent words and a request, 5 percent words and power off 8 s later if still at 5 or less on battery. Each step needs 3 polls in a row, fires once, and re-arms 5 points above its level or with any cable | `power.ladder` | `fw:main/hal/maipai_battery_core.h:17`, `fw:main/hal/maipai_battery_core.h:45`, `fw:main/hal/maipai_daily.cc:60` | shipped | `self.logs.read` line `battery N percent: chirp`, `ask` or `sleep` (tag `MAIPAI-DAILY`); `battery N percent, on battery: powering off before the power is lost` |
| What the steps do (T06): chirp sound, spoken line `battery_low`, banner words with the level ("Battery 9%. Plug in the USB cable.", 6 s), event `battery` with `level` and `step`, tired face by step, amber light at 20 or less, pulsing amber at 10 or less, green while a cable charges at 20 or less | `power.ladder` | `fw:main/hal/maipai_daily.cc:81`, `fw:main/hal/maipai_battery_core.h:104`, `fw:main/hal/maipai_battery_core.h:121` | shipped | none read-only: the `battery` event is only in `self.robot.get_events`, which clears the queue. Light and words: `self.screen.record_status` reads a recording, not the live screen |
| Test tool: `self.battery.simulate` level 0 to 100 drives the ladder; the simulated 5 percent never powers off | `power.ladder` | `fw:main/hal/maipai_daily.cc:300` | shipped | none read-only: `self.battery.simulate` changes state |
| Movement and feature limits by level on battery: head bands at under 50, 30, 15 and 8 percent (scale 100, 80, 50, 25, 0); no full dance in band 2 and none in bands 3 and 4; music never starts under 20 percent and stops a dance under 40; a wireless update is refused under 40 percent unless charging | `power.ladder`, `motion.limiter` | `fw:main/hal/maipai_motion_limit_core.h:55`, `fw:main/hal/hal_mcp.cpp:157`, `fw:main/hal/maipai_music.cc:278`, `fw:main/hal/maipai_update.cc:145` | shipped | `self.motion.status` fields `battery_band` (none, mild, limited, minimal, hold), `scale`, `speed_cap`, `dance_max`, `reasons` |
| Idle power: the sleep callback at 300 s and power off at the saved idle shutdown time (default 600 s) count only while the unit is idle and the hub websocket is not open, and only while discharging; the host also calls `self.power.keep_awake` about once a minute | `power.keepawake` | `fw:main/hal/board/stackchan.cc:482`, `fw:main/hal/board/stackchan.cc:406`, `fw:xiaozhi-esp32/main/application.cc:1579`, `fw:main/hal/hal_mcp.cpp:789`, `fw:main/hal/hal.h:118` | shipped | `self.logs.read` line `Power save timer enabled: external_power=N, discharging=N, allowShutdownWhenCharging=N` (tag `M5Stack-StackChan-Board`) |
| Where the numbers show: tool `self.battery.get_status` returns `percent` and `charging`; the Settings sheet shows a battery item and a status glyph; the banner strip shows a battery glyph under 20 percent off the cable; the host dashboard reads the same tool | `power.battery` | `fw:main/hal/hal_mcp.cpp:372`, `fw:main/hal/maipai_pages_core.h:848`, `fw:main/hal/maipai_banner_core.h:369`, `host/maipai_body/app.py:5334` | shipped | `self.motion.status` field `battery`. `self.battery.get_status` is in the image but not on the lab list; each call logs `battery status: {...}` (tag `HAL-MCP`) |
| Host ladder: warn at 20, degrade at 15, dock at 10, sleep at 5, 3 point hysteresis, one line per rung per discharge, charging clears all | `power.ladder` | `maipai_bot_host/presence/power.py:1`, `maipai_bot_host/presence/power.py:38`, `host/maipai_body/bodies/stackchan/light_wiring.py:1` | partial | none read-only: host log only. Two ladders run; the unit's and the host's rungs differ |

## Known gaps

- `self.battery.get_status` reports `percent` 100 and `charging` false when the chip has never given a good read. Nothing in the answer says "unknown" (`fw:main/hal/board/stackchan.cc:896`). The host docstrings say a failed read gives 0 percent (`maipai_bot_host/presence/power.py:26`, `host/maipai_body/bodies/stackchan/light_wiring.py:7`); in this tree a failed read keeps the last good value, and only "no read yet" gives 100.
- Two ladders exist with different rungs: the unit's (20, 10, 5) and the host's (20, 15, 10, 5). Both can speak or act on one discharge.
- `fw:main/hal/maipai_daily.cc:81` says the battery light is "amber, red, or green"; the code never returns red (`fw:main/hal/maipai_battery_core.h:121`).
- The unit's "sleep" at 300 s idle only calls `SetPowerSaveMode`, which the base display answers with a log line (`fw:xiaozhi-esp32/main/display/display.cc:51`); the CPU frequency is not changed because `PowerSaveTimer` is built with `-1` (`fw:main/hal/board/stackchan.cc:496`). The power off at 600 s idle on battery is the real effect, and the idle count only runs while the hub link is down (`fw:xiaozhi-esp32/main/application.cc:1579`).
- No battery current or capacity is known. `docs/dev/battery-and-power.md` lists the drain and charge tables as "to measure"; `self.bench.power_probe` and `self.bench.power_log` exist only in bench images.

## Unproven

- UNPROVEN: that the unit powers itself off at 600 s idle on battery with the hub link down on this build. The timer code and the 600 s default are read; the saved value is read from flash at start (`fw:main/hal/board/hal_bridge.cc:176`). Deciding check: `self.logs.read` after boot, look for `Init power save timer: sleep=300 s, shutdown=N s` (tag `M5Stack-StackChan-Board`) and read N.
- UNPROVEN: the battery percent the unit shows is accurate. The gauge is the chip's own estimate and the capacity is not in the code. Deciding check: `self.motion.status` field `battery` against a logged discharge (`docs/dev/battery-and-power.md`, section 4).

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.motion.status`: `battery`, `battery_band`, `usb`, `usb_limit`

## From the code

Everything below is read from the code on each run.

Unit tools (5): `self.battery.get_status`, `self.battery.simulate`, `self.bench.power_log`, `self.bench.power_probe`, `self.power.keep_awake`.

Build switches its patches add (1): `CONFIG_MAIPAI_LOW_BATTERY`.

Settings keys (1): `robot.power.warn_at`.

Firmware files its patches touch (14; the number is how many patches): `firmware/main/hal/hal_mcp.cpp` (4), `firmware/main/hal/board/hal_bridge.h` (2), `firmware/main/hal/board/stackchan.cc` (2), `firmware/main/hal/maipai_battery_core.h` (2), `firmware/main/hal/maipai_daily.cc` (2), `firmware/main/hal/maipai_powerprobe.cc` (2), `firmware/main/Kconfig.projbuild` (1), `firmware/main/hal/board/stackchan_display.cc` (1), `firmware/main/hal/hal.cpp` (1), `firmware/main/hal/hal_servo.cpp` (1), `firmware/main/hal/maipai_daily.h` (1), `firmware/main/hal/maipai_power_core.h` (1), `firmware/main/stackchan/motion/servo.cpp` (1), `firmware/main/stackchan/motion/servo.h` (1).

## Patches

6 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `C01` | C01-battery-status | hal_mcp.cpp |
| patch `074` | 074-keep-awake-tool | hal_mcp.cpp |
| patch `T01` | T01-low-battery-ladder | Kconfig.projbuild, hal_bridge.h, stackchan.cc, stackchan_display.cc and 5 more |
| patch `SF48` | SF48-bench-power-probe | hal_bridge.h, stackchan.cc, hal_mcp.cpp, hal_servo.cpp and 4 more |
| patch `SF61` | SF61-bench-power-log | maipai_powerprobe.cc |
| patch `T06` | T06-low-battery-words-level-and-light | maipai_battery_core.h, maipai_daily.cc |

# How it works: Head and servo motion

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `head-motion`. Systems: `motion`. Status: partial. Checked against the code of 2026-11-25.

Every head target ends in `Servo::update_angle_anim_target`. A caller first tags its command with a source (`MP_MOVE_AS`). The servo layer asks the door (`maipai_motion_hold`), which reads the gates and the owner of the head. If it answers no, the head holds and `refused_count` rises. If yes, the limiter scales the angle, the speed and the spring for carried, tilt, USB cable and battery. A servo task steps the animation every 20 ms at a real-time clock, and the servo driver writes the bus. The door is the first half of foundation 10 only: it decides per command, with no step loop, no budgets and no safe center after a hold.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Servo driver and clock. Two servos on one bus (yaw id 1, range -1280 to 1280; pitch id 2, range 30 to 870, tenths of a degree). Pitch has stall protection: a confirmed stall shrinks that servo's limit to the stall angle and stops there. Servo task every 20 ms (priority 4, 3072-byte stack). The step runs at the real elapsed time (10 to 50 ms), with a ceiling of 400 degrees a second times the limiter scale. | `motion.servo` | `fw:main/hal/hal_servo.cpp:375` (yaw), `:384` (pitch), `:228-317` (stall), `fw:main/hal/hal.cpp:205`, `:294` (task), `fw:main/hal/maipai_servo_clock_core.h:16-18`, `fw:main/stackchan/motion/servo.cpp:88-123` | shipped | `self.motion.status` fields `peak_dps` and `applied`. `self.logs.read` line `stall detected` (tag `ScsServo`). `self.bench.servo_rate` is not on the lab host list. |
| Motion arbiter, the door. Nine sources in priority order: `safe`, `user`, `dance`, `game`, `seek`, `pet`, `gesture`, `speak`, `idle` (enum `marb_src_t`). A lower number wins. A busier source is refused `busy`. `speak` and `idle` never take the head from another owner. Hold per source after a command: user 3000 ms, dance 1500, game 1500, seek 1500, pet 1000, gesture 1000, speak 400, idle 800, safe none. A refusal sets a plain reason (`last_why`). | `motion.arbiter` | `fw:main/hal/maipai_marb_core.h` (`marb_allow`), `fw:main/hal/maipai_motion_limit.cc:120` (`hold_for`), `:160` (`maipai_motion_hold`), `:126` (`say_why`) | partial (MA01 `marb_offer`, `marb_step`, `marb_release` and the budgets are in the core but nothing calls them) | `self.motion.status` field `refused_count`. `self.bench.door_test` is dev images only and is not in the nofont image. |
| Who uses which source. Tagged: `safe` (level after a dance, sleep pitch, pickup home), `user` and `idle` (host `set_head_angles`), `dance` (beat dance), `seek`, `pet`, `speak`, `idle` (idle motion). `game` and `gesture` have no caller. Keyframe dances and any other untagged command skip ownership but still meet the gates and the limiter. | `motion.arbiter` | `fw:main/hal/hal_mcp.cpp:448` (`door_src`), `fw:main/hal/maipai_seek.cc:220`, `fw:main/stackchan/modifiers/head_pet.h:148`, `fw:main/stackchan/modifiers/speaking.h:126`, `fw:main/stackchan/modifiers/idle_motion.h:85-113`, `fw:main/stackchan/modifiers/beat_dance.h:95`, `fw:main/stackchan/modifiers/imu.h:62`, `fw:main/hal/board/stackchan_display.cc:1977` | shipped | none read-only: the tag is not reported. See the next row for dance and idle. |
| Motion source log (MS01). The door notes a move from `dance` or `idle` only, at most once in 5 s per source, as a log line and a device event `move_src` with `"source"`. | `motion.arbiter` | `fw:main/hal/maipai_movesrc_core.h:8` (5000 ms), `:31` (`mvs_note`), `fw:main/hal/maipai_motion_limit.cc:172-177` | shipped | `self.logs.read` line `servo move from dance` or `servo move from idle` (tag `MAIPAI-MOTION`). The event queue is read with `self.robot.get_events`, which clears it, so it is not read-only. |
| Gates in force. Listening or connecting (ML02: no motion at all, untagged commands too). Speaking: only `user`, `dance`, `gesture`, `speak`. Carried. Side, face down or inverted (scale 0). Battery hold (scale 0). Full quiet (`maipai_quiet`) holds the head and stops a move under way. Not wired as gates: open turn, servo rest, brownout, night. Privacy mute is not a motion gate. No safe-mode gate exists. | `motion.arbiter` | `fw:main/hal/maipai_motion_limit.cc:109-118` (`gates_now`), `:160-189`, `fw:main/hal/maipai_marb_core.h` (`marb_gate_allows`), `fw:main/stackchan/motion/servo.cpp:100`, `:224`, `:230` | shipped | `self.motion.status` fields `state`, `reasons`, `refused_count`. `self.privacy.get` for the full quiet flag. |
| Limiter, battery and charging. Carried (debounced 150 ms on, 1 s off): no movement. Orientation from the IMU: upright full; tilted 15 to 45 degrees 30 percent, speed 40, dance step 2; side or inverted none; no reading for 2 s 50 percent. USB cable and not carried (`usb_limit` limited, the default): 50 percent, speed 60, dance step 3. Cable out, battery ladder: over 50 percent none; 30 to 50 mild (80); 15 to 30 limited (50, speed 60, dance step 3); 8 to 15 minimal (25, speed 50, no dance); under 8 hold. The strictest rule wins. Only the cable matters here, not the charging flag. | `motion.limiter` | `fw:main/hal/maipai_motion_limit_core.h:27-57` (constants), `:255-307` (`mml_source_limits`, `mml_dance_max`), `fw:main/hal/maipai_motion_limit.cc:84-98` (feeds), `:308` (`self.motion.set`) | shipped | `self.motion.status` fields `state`, `usb`, `battery`, `battery_band`, `scale`, `speed_cap`, `dance_max`. |
| Calibration. `self.motion.calibrate_level` (arg `clear`) stores the pitch-plane angle that the IMU reads when the robot stands level, in NVS namespace `mp_motion` key `level_ref`. It refuses unless the pull is about 1 g, pitch within 6 degrees, roll under 5, and the angle within 25 degrees. `clear` true removes it. The servo zero point is separate (NVS namespace `servo`, `zero_pos_1` and `zero_pos_2`). | `motion.limiter` | `fw:main/hal/maipai_motion_limit.cc:327-350`, `fw:main/hal/maipai_motion_limit_core.h:145-156` (`mml_level_ref`), `fw:main/hal/hal_servo.cpp:46-60` | shipped | `self.motion.status` field `tilt_deg` at rest on a level table. `self.motion.calibrate_level` changes state. |
| `self.motion.status` fields. `ok`; `state` (free, usb_limited, battery_limited, orientation_limited, carried); `reasons` (text); `usb` and `carried` (booleans); `orientation` (upright, tilted, side, inverted, unknown); `tilt_deg`; `usb_limit` (limited or off); `battery` (percent, -1 unknown); `battery_band` (none, mild, limited, minimal, hold); `scale` (percent of the excursion); `speed_cap` (0 to 1000); `dance_max` (0 to 4); `refused_count`; `limited_count`; `peak_dps` with `yaw`, `pitch`, `yaw_first_step_deg`, `pitch_first_step_deg`, `yaw_window`, `pitch_window` (lifetime highest speed in whole degrees a second; a read does not reset it); `applied` with `state`, `age_ms`, `angle_in`, `angle_out`, `scale`, `speed_in`, `speed_out`, `speed_pct` (what the limiter last got and gave back). It carries no `owner` and no `gates` field. | `motion.arbiter` | `fw:main/hal/maipai_motion_limit.cc:265-307`, `host/maipai_body/bodies/stackchan/motion_limit.py` (`parse_status`) | shipped | `self.motion.status`. |
| Host and tool caps. The unit refuses more than 40 `set_head_angles` calls in 60 s (038). While the unit is idle and idle movement is off (the default, 037), a host look is answered ok and ignored unless it carries `source` `user` (L04, Y01). A `remote` move needs the cue token (TC01, FM03). The host gate allows 30 moves a minute, holds still while listening or when the unit is limited, and no longer blocks a spoken head command for charging. | `motion.arbiter` | `fw:main/hal/hal_mcp.cpp:121`, `:399-465`, `fw:main/hal/maipai_headgate_core.h:8`, `host/maipai_body/bodies/stackchan/head_gate.py:23` (cap), `:97-120` (`_decide`), `host/maipai_body/app.py:2397-2404` | shipped | `self.logs.read` line `set_head_angles refused` (tag `HAL-MCP`). |

## Known gaps

- The arbiter is the core of MA01 and one call (`marb_allow`) from MA02. `marb_offer`, `marb_step` and `marb_release` have no caller, so there is no safe center 300 ms after a hold, no per-source budget and no gate that stops a move under way. Evidence: `fw:main/hal/maipai_marb_core.h`, `fw:main/hal/maipai_motion_limit.cc:170`.
- Gate bits `open turn`, `servo rest`, `brownout`, `full quiet` and `night` exist in the core but `gates_now` never sets them. Full quiet works through `maipai_quiet` in the servo layer instead. Evidence: `fw:main/hal/maipai_motion_limit.cc:109-118`, `fw:main/stackchan/motion/servo.cpp:224`.
- `self.motion.status` has no `owner`, `gates` or per-source refused fields, and no `servo_rest` or `bus_error` state. Evidence: `fw:main/hal/maipai_motion_limit.cc:295-299`.
- A carried or side robot also refuses `safe` moves, because `marb_gate_allows` blocks every source then. Foundation 10 says `safe` is exempt only for some gates. Evidence: `fw:main/hal/maipai_motion_limit.cc:160-188`, `docs/design/foundation/10-movement-system.md`.
- The stall guard protects the pitch servo only and shrinks its limit instead of resting for 5 minutes. Evidence: `fw:main/hal/hal_servo.cpp:384-386`, `:291-317`.

## Unproven

- UNPROVEN: the nofont image on the bench robot lacks `self.bench.door_test` and `self.motion.force`. Deciding check: `self.motion.status` works, then call `tools/list` on the lab host and confirm neither name is listed (the build config at `build-nofont/config/sdkconfig.h` has `CONFIG_MAIPAI_DEV_CAPTURE` and `CONFIG_MAIPAI_FACE_BENCH` unset).
- UNPROVEN: the lifetime `peak_dps.pitch` on build 12524 after a nod dance is above 0. Deciding check: run a dance from step 2, then read `self.motion.status` field `peak_dps.pitch`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.motion.status`: `state`, `reasons`, `usb`, `carried`, `orientation`, `scale`, `speed_cap`, `refused_count`, `limited_count`

## From the code

Everything below is read from the code on each run.

Unit tools (11): `self.bench.door_test`, `self.bench.heap_info`, `self.bench.heap_trace`, `self.bench.say_test`, `self.motion.calibrate_level`, `self.motion.force`, `self.motion.set`, `self.motion.status`, `self.robot.get_head_angles`, `self.robot.set_head_angles`, `self.robot.set_idle_motion`.

Build switches its patches add (0): none.

Firmware files its patches touch (46; the number is how many patches): `firmware/main/hal/maipai_motion_limit.cc` (10), `firmware/main/stackchan/motion/servo.cpp` (7), `firmware/main/hal/hal_mcp.cpp` (6), `firmware/main/hal/maipai_motion_limit_core.h` (5), `firmware/main/stackchan/motion/servo.h` (5), `firmware/main/hal/maipai_bench.cc` (3), `firmware/main/hal/maipai_servo_clock_core.h` (3), `firmware/main/hal/board/hal_bridge.cc` (2), `firmware/main/hal/board/hal_bridge.h` (2), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/main/hal/board/stackchan_display.h` (2), `firmware/main/hal/maipai_marb_core.h` (2), `firmware/main/hal/maipai_motion_limit.h` (2), `firmware/main/stackchan/motion/motion.cpp` (2), `firmware/xiaozhi-esp32/main/application.cc` (2), `firmware/xiaozhi-esp32/main/protocols/websocket_protocol.cc` (2), `firmware/main/hal/hal.cpp` (1), `firmware/main/hal/hal_imu.cpp` (1), `firmware/main/hal/hal_servo.cpp` (1), `firmware/main/hal/hal_ws_avatar.cpp` (1) and 26 more.

## Patches

19 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `038` | 038-head-move-cap | hal_mcp.cpp |
| patch `037` | 037-idle-motion-tool | hal_bridge.cc, hal_bridge.h, stackchan_display.cc, stackchan_display.h and 1 more |
| patch `L04` | L04-ignore-idle-host-looks | hal_bridge.cc, hal_bridge.h, stackchan_display.h, hal_mcp.cpp |
| patch `Y01` | Y01-user-head-moves-pass-the-idle-gate | hal_mcp.cpp, maipai_headgate_core.h |
| patch `S11` | S11-turn-to-faces-setting | maipai_prefs_core.h |
| patch `ML01` | ML01-movement-limiter-at-the-servo-layer | hal_imu.cpp, hal_mcp.cpp, hal_servo.cpp, maipai_motion_limit.cc and 5 more |
| patch `SF08` | SF08-stamp-window-lock-backoff-servo-lock | maipai_heal.cc, maipai_lock.cc, maipai_lock_core.h, maipai_picface.cc and 5 more |
| patch `SF28` | SF28-servo-clock-real-time | maipai_servo_clock_core.h, servo.cpp, servo.h |
| patch `SF31` | SF31-servo-task-and-limiter-applied | hal.cpp, maipai_bench.cc, maipai_motion_limit.cc, servo.cpp and 1 more |
| patch `SF34` | SF34-head-limiter-barge-bench | maipai_barge.cc, maipai_barge.h, maipai_bench.cc, maipai_motion_limit.cc and 6 more |
| patch `SF38` | SF38-ceiling-zero-and-light-lock | maipai_servo_clock_core.h, neon_light.cpp, neon_light.h |
| patch `SF39` | SF39-limiter-failclosed-peak-heap | maipai_bench.cc, maipai_motion_limit.cc, maipai_motion_limit_core.h, servo.cpp and 1 more |
| patch `SF103` | SF103-review-fix-orientation-hold-cap | maipai_motion_limit.cc, maipai_motion_limit_core.h |
| patch `SF116` | SF116-review-fixes-r2-limiter-settings-serial-servo-reconnect | hal_ws_avatar.cpp, maipai_motion_limit.cc, maipai_motion_limit_core.h, maipai_serial_tools.cc and 7 more |
| patch `ML02` | ML02-no-motion-while-listening | maipai_motion_limit.cc |
| patch `MA01` | MA01-motion-arbiter-core | maipai_marb_core.h |
| patch `MA02` | MA02-motion-door | stackchan_display.cc, hal_mcp.cpp, maipai_marb_core.h, maipai_motion_limit.cc and 8 more |
| patch `MA03` | MA03-door-test-tool | maipai_motion_limit.cc |
| patch `MS01` | MS01-motion-source-log | maipai_motion_limit.cc, maipai_movesrc_core.h |

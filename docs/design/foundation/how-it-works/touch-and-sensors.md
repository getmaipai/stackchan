# How it works: Touch and sensors

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `touch-and-sensors`. Systems: `sense`, `vision`. Status: partial. Checked against the code of 2026-11-25.

Three sensors tell the robot a person is there: the touch glass, the head touch strip and the motion sensor (IMU). Each has its own task on the unit. A sensor task reports; it does not pick a reaction. The unit reacts on its own (a face, a short line, waking the screen, ending a timer or a dance) and also queues a named event, at most 16, that the host reads every 0.5 s with `self.robot.get_events`. That read clears the queue. The camera is not a trigger by itself: the face seeker looks when a sensor, a sound or the wake word says to, and turns the head toward movement. The on-unit face detector (FD01 to FD04) is not in the shipped image. Face detection runs on the host, which tells the unit with `self.banner.face_seen`. The host's looks need frames from the unit: patch SF44 opens the avatar socket to the paired host (port 8766, the voice credentials), the host asks with 0x05 and the unit sends a frame about every 350 ms, refused under vision off, mute, the lock, full quiet or night; `self.avatar.status` reads the counters. SF44b starts that service at boot (the stock avatar app and its loop are not in this build) and ticks it from its own task. SF44c keeps both avatar task stacks in PSRAM (core 1, priority 1). SF44d starts the service from the update task once the voice app is ready (the call after the app's loop never ran) and names every reason it stays shut.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Touch glass: FT6336 chip, five face regions, tap or hold toggles mute, vision or quiet, tap elsewhere starts a listen, a press wakes a dim screen | `screen.touch` | `fw:main/hal/board/stackchan.cc:577`, `fw:main/hal/board/stackchan_display.cc:2028`, `fw:main/hal/maipai_touch_core.h`, `fw:main/hal/maipai_screen.cc:67` | shipped | `self.logs.read` line `face touch toggle: action N at (x,y) held N ms` (tag `StackChanAvatarDisplay`), then `self.privacy.get` fields `muted`, `vision_off`, `quiet`. Wake line: `screen was dim (L, saved S): restored on <why>` (tag `MAIPAI-SCREEN`) |
| Head touch strip: Si12T chip, read every 50 ms. A press is 2 samples at reading 2 or more, or 32 samples at reading 1. A swipe is a move of 40 percent along the strip | `sense.head_touch` | `fw:main/hal/hal_head_touch.cpp:23`, `fw:main/hal/hal_head_touch.cpp:190`, `fw:main/hal/maipai_dance_touch_core.h:14` | shipped | none read-only: events `head_touch`, `head_swipe_forward`, `head_swipe_back` exist only in `self.robot.get_events`, which clears the queue. The tool is not on the lab list |
| IMU reader (BMI270, 20 ms task), shake (sum of axis change over 9.0 m/s2 between samples 100 ms apart), orientation (which axis is down) | `sense.imu`, `sense.orient` | `fw:main/hal/hal_imu.cpp:30`, `fw:main/hal/hal_imu.cpp:55`, `fw:main/hal/maipai_orient_core.h:19` | shipped | `self.logs.read` lines `Shake Detected` (the log text ends with an exclamation mark) and `orientation {"axis":...} (changed)` (tag `HAL-IMU`); `self.motion.status` fields `orientation`, `tilt_deg` |
| Pickup detector: events `lifted`, `carried`, `set_down`, `shaken` with the axis, debounced 1.5 s. The unit's own head moves and speech blind it for 1.5 s | `sense.pickup` | `fw:main/hal/maipai_pickup.cc:61`, `fw:main/hal/maipai_pickup_core.h:38` | shipped | `self.motion.status` field `carried` (true while held). The four events: none read-only (`self.robot.get_events` clears) |
| Event queue and host poll: 16 slots, oldest dropped, each with `kind` and `at_ms`. The host asks every 0.5 s, filters lone head touches, then wakes, reacts or ends a dance | `bus.events` | `fw:main/hal/hal_mcp.cpp:91`, `fw:main/hal/hal_mcp.cpp:971`, `host/maipai_body/app.py:1795`, `host/maipai_body/bodies/stackchan/head_touch_filter.py:18` | shipped | none read-only: `self.robot.get_events` clears the queue. Host log line `unit touch: head_touch strong=1` |
| Camera and the camera-on cue: every photo or frame read shows the glyph (3 s after a photo, 2.5 s after a stream read) and wakes a dark screen. Nothing is read while `vision_off` | `vision.camera`, `vision.cue` | `fw:main/hal/board/stackchan_camera.cc:8`, `fw:main/hal/board/stackchan_display.cc:2268`, `fw:main/hal/maipai_cue_core.h:14` | shipped | `self.privacy.get` field `vision_off`. The cue: none read-only (`self.camera.cue_test` draws it) |
| Face seeker: a motion watch on a 40 by 30 gray picture, turns the head toward the biggest mover. Setting `turn_to_faces` off, talk or always (default always). Looks on a sensor trigger, else once every 30 s; at most 4 turns a minute | `vision.seek` | `fw:main/hal/maipai_seek.cc:50`, `fw:main/hal/maipai_seek_core.h:55`, `fw:main/hal/maipai_seek_core.h:68`, `fw:main/hal/maipai_seek_wire_core.h:348`, `fw:main/hal/maipai_tbprefs.cc:66` | shipped | `self.logs.read` lines `seek t=N st=A>B pan=N` (tag `MAIPAI-SEEK`). `self.look.status` is in the image but not on the lab list |
| On-unit face detector (FD01 to FD04): ESP-DL model, face center and score, optional head tracker (off at boot, armed by `self.look.detect_track`) | `vision.detect` | `fw:main/hal/maipai_facedet.cc`, `fw:main/hal/maipai_facedet_tools.cc:130`, `fw:main/hal/maipai_face_track_core.h`, `fw:sdkconfig.fnofont:1077`, `fw:sdkconfig.fdetect.defaults:2` | partial | none read-only: the nofont image has `# CONFIG_MAIPAI_FACE_DETECT is not set` and no `self.look.detect_status` string in its ELF. In the `fdetect` bench image only, `self.look.detect_status` |
| Face-seen glyph: the host finds a face in a camera look and calls `self.banner.face_seen`; the strip shows a face glyph for 3 s (at most 10), only while Status icons is on | `anim.banner`, `vision.detect` | `host/maipai_body/bodies/stackchan/face_seen.py:29`, `fw:main/hal/maipai_banner_tools.cc:58`, `fw:main/hal/maipai_banner.cc:612` | shipped | none read-only: `self.banner.face_seen` changes the screen |
| Double knock from the IMU (wakes a sleeping robot) | `sense.knock` | `maipai_bot_host/presence/knock.py:1`, `maipai_bot_host/run_loop.py:1034`, `host/maipai_body/bodies/stackchan/adapter.py:535` | design | none read-only: the StackChan adapter marks the IMU as unsupported, so the detector never gets a reading |

## Known gaps

- The knock detector reads the IMU through the host seam, and the StackChan adapter says "no IMU read tool" (`host/maipai_body/bodies/stackchan/adapter.py:535`, `:551`). No firmware tool returns raw accelerometer values, so a double knock cannot wake this robot yet.
- `systems.json` lists `touch_down`, `touch_up`, `touch_path` for `screen.touch` and `face_seen` and `camera` events for `vision`. No firmware code pushes any of them (`fw:main/hal/hal_mcp.cpp` pushes only `head_touch`, `head_swipe_forward`, `head_swipe_back`, `shake`, plus pickup, orientation and others). The host knows the glass only through the face toggles and the `head_touch` event with `screen=1`.
- The host phantom filter checks `tap` and `held_ms` extras (`host/maipai_body/bodies/stackchan/head_touch_filter.py:59`). The firmware never sends `held_ms`, and sends `tap` only for a screen wake (`fw:main/hal/maipai_screen.cc:87`) and a dance stop (`fw:main/hal/hal_mcp.cpp:290`). A real stroke passes by the `strong` flag.
- `host/maipai_body/bodies/stackchan/companion.py:33` lists a `head_touch_stats` event. Nothing in the firmware tree pushes it.
- The `shake` event (stock IMU task, threshold 9.0) and the `shaken` event (pickup detector, needs 4 opposite strokes in 1 s) are two separate detectors. The host reaction listens for `shake` only (`host/maipai_body/bodies/stackchan/reactions.py:101`).

## Unproven

- UNPROVEN: the shipped nofont image has no face detector code. The ELF has no `self.look.detect_status` string, and the config is off, but no build log was read. Deciding check: call `self.look.detect_status` on the unit and expect an unknown-tool answer (the tool is not on the lab list, so the coordinator runs it directly).
- UNPROVEN: how often the seeker really looks on the unit. Deciding check: `self.logs.read` with `lines` 200, count `MAIPAI-SEEK` lines `seek t=... watch frames=` (one summary line a minute while idle) and read `frames=`.
- UNPROVEN: that frames reach the host from a flashed unit and the host finds a face in them. Deciding check after the flash: `self.avatar.status` answers connected true and frames_sent above 0, and the host's minute line says `a face in` above 0 with a face in view.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.privacy.get`: `vision_off`
- `self.motion.status`: `carried`, `orientation`, `tilt_deg`

## From the code

Everything below is read from the code on each run.

Unit tools (15): `self.avatar.status`, `self.banner.face_seen`, `self.camera.cue_test`, `self.camera.snap_begin`, `self.camera.snap_end`, `self.camera.snap_piece`, `self.look.bench_address`, `self.look.calibrate`, `self.look.claim`, `self.look.detect_status`, `self.look.detect_test`, `self.look.detect_track`, `self.look.release`, `self.look.status`, `self.robot.get_events`.

Build switches its patches add (14): `CONFIG_MAIPAI_AVATAR_TO_HOST`, `CONFIG_MAIPAI_DEV_LOOK`, `CONFIG_MAIPAI_FACE_DETECT`, `CONFIG_MAIPAI_FACE_DETECT_DEFAULT_MODEL`, `CONFIG_MAIPAI_FACE_DETECT_MIN_BLOCK_INTERNAL`, `CONFIG_MAIPAI_FACE_DETECT_MIN_FREE_INTERNAL`, `CONFIG_MAIPAI_FACE_DETECT_MODEL_MSRMNP`, `CONFIG_MAIPAI_FACE_DETECT_MODEL_PICO224`, `CONFIG_MAIPAI_FACE_DETECT_RATE_HZ`, `CONFIG_MAIPAI_FACE_DETECT_SCORE_PCT`, `CONFIG_MAIPAI_FACE_DETECT_UNLOAD_S`, `CONFIG_MAIPAI_FACE_TRACK`, `CONFIG_MAIPAI_FACE_TRACK_HOUR_MIN`, `CONFIG_MAIPAI_FACE_TRACK_TILT`.

Firmware files its patches touch (67; the number is how many patches): `firmware/main/hal/hal_mcp.cpp` (10), `firmware/main/hal/board/stackchan_display.cc` (7), `firmware/main/hal/maipai_seek.cc` (7), `firmware/main/hal/board/stackchan_camera.cc` (5), `firmware/main/hal/hal_ws_avatar.cpp` (5), `firmware/main/hal/maipai_seek_core.h` (5), `firmware/main/Kconfig.projbuild` (4), `firmware/main/hal/hal.cpp` (4), `firmware/main/hal/hal_head_touch.cpp` (4), `firmware/main/hal/maipai_avatar.h` (4), `firmware/main/hal/maipai_seek_wire_core.h` (4), `firmware/main/hal/maipai_touch_core.h` (4), `firmware/main/hal/board/hal_bridge.h` (3), `firmware/main/hal/hal_imu.cpp` (3), `firmware/main/hal/maipai_avatar_core.h` (3), `firmware/main/hal/maipai_face_track_core.h` (3), `firmware/main/hal/maipai_pickup.cc` (3), `firmware/main/hal/board/stackchan_camera.h` (2), `firmware/main/hal/board/stackchan_display.h` (2), `firmware/main/hal/maipai_facedet.cc` (2) and 47 more.

## Patches

38 of 650 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `C04` | C04-shake-threshold | hal_imu.cpp, motion_detector.h |
| patch `047` | 047-tap-handling | stackchan_display.cc, application.cc |
| patch `021` | 021-device-events-tool | hal_mcp.cpp |
| patch `048` | 048-head-touch-filter | hal_head_touch.cpp, hal_mcp.cpp, head_pet.h |
| patch `056` | 056-pet-by-peak-reading | hal_head_touch.cpp, hal_mcp.cpp |
| patch `080` | 080-weak-runs-are-maybes | hal_head_touch.cpp, hal_mcp.cpp |
| patch `093` | 093-timer-touch-stop | stackchan_display.cc, hal_mcp.cpp |
| patch `105` | 105-face-touch-toggles | hal_bridge.h, stackchan_display.cc, stackchan_display.h, hal_mcp.cpp and 4 more |
| patch `T05` | T05-camera-on-cue | hal_bridge.h, stackchan_camera.cc, stackchan_display.cc, maipai_cue_core.h and 1 more |
| patch `I01` | I01-orientation-event | hal_imu.cpp, maipai_orient_core.h |
| patch `TB04` | TB04-pickup-detection | hal_imu.cpp, maipai_pickup.cc, maipai_pickup.h, maipai_pickup_core.h and 1 more |
| patch `V11` | V11-eye-touch-regions | maipai_touch_core.h |
| patch `M06` | M06-camera-dma-in-psram | sdkconfig.core.defaults |
| patch `FI02` | FI02-camera-vsync-queue-first | CMakeLists.txt, camera_vsync.cmake |
| patch `S10` | S10-face-seek-core | maipai_seek_core.h |
| patch `S12` | S12-seek-core-measured-geometry | maipai_seek_core.h |
| patch `S13` | S13-seek-wire-core-and-camera-grab | hal_bridge.cc, hal_bridge.h, stackchan_camera.cc, stackchan_camera.h and 4 more |
| patch `S14` | S14-seek-task-tools-and-setting | Kconfig.projbuild, hal_mcp.cpp, maipai_listen.cc, maipai_seek.cc and 3 more |
| patch `FD01` | FD01-face-detect-build-switch-and-components | CMakeLists.txt, Kconfig.projbuild, maipai_bench_clips_stub.c, maipai_seek.cc and 3 more |
| patch `FD02` | FD02-face-detect-task-and-camera-window | stackchan_camera.cc, stackchan_camera.h, maipai_facedet.cc, maipai_facedet.h and 1 more |
| patch `FD03` | FD03-face-detect-bench-tools | maipai_facedet.h, maipai_facedet_tools.cc, maipai_seek.cc |
| patch `FD04` | FD04-face-track-control-loop-and-seek-hook | maipai_face_track_core.h, maipai_pickup.cc, maipai_pickup.h, maipai_seek.cc |
| patch `NX05` | NX05-face-seen-glyph-and-tool-in-the-banner-strip | hal_mcp.cpp, maipai_banner.cc, maipai_banner.h, maipai_banner_core.h and 3 more |
| patch `NX06` | NX06-face-seeker-default-always-and-safe-gates | maipai_prefs_core.h, maipai_seek.cc, maipai_seek_core.h, maipai_seek_wire_core.h and 2 more |
| patch `SF17` | SF17-seek-stamps-read-long-past | maipai_face_track_core.h, maipai_seek.cc, maipai_seek_core.h, maipai_seek_wire_core.h |
| patch `SF55` | SF55-seek-looks-on-a-trigger-and-a-30s-net | hal_head_touch.cpp, maipai_pickup.cc, maipai_seek.cc, maipai_seek.h and 2 more |
| patch `SF59` | SF59-camera-switch-quick-action | maipai_pages_core.h, maipai_pages_unit.cc |
| patch `SF83` | SF83-core-guards-from-static-analysis | maipai_face_track_core.h, maipai_filler_core.h, maipai_games_core.h |
| patch `SF180` | SF180-ignored-touch-hint | stackchan_display.cc, maipai_touch_core.h |
| patch `FM08` | FM08-dev-camera-snapshot | Kconfig.projbuild, stackchan_camera.cc, hal_mcp.cpp, maipai_snap.cc and 2 more |
| patch `SF44` | SF44-camera-frames-to-the-host-over-the-avatar-socket | Kconfig.projbuild, stackchan_camera.cc, hal_mcp.cpp, hal_ws_avatar.cpp and 2 more |
| patch `SF44b` | SF44b-start-the-avatar-service | hal.cpp, hal_ws_avatar.cpp, maipai_avatar.h |
| patch `SF44c` | SF44c-avatar-task-stacks-in-psram | hal.cpp, hal_ws_avatar.cpp, maipai_avatar.h, avatar_socket.cpp |
| patch `SF44d` | SF44d-start-the-avatar-service-from-the-update-task | hal.cpp, hal_ws_avatar.cpp, maipai_avatar.h, maipai_avatar_core.h |
| patch `PB01` | PB01-privacy-boot-runs-at-first-standby | hal.cpp, maipai_boot_once_core.h |
| patch `PB02` | PB02-mic-off-readback-and-privacy-boot-log | maipai_micoff_core.h, maipai_privacy.cpp, cores3_audio_codec.cc |
| patch `SF317` | SF317-eyes-and-mouth-change-only-on-a-hold-both-ways | stackchan_display.cc, maipai_touch_core.h |
| patch `AV01` | AV01-avatar-address-from-the-enrolled-host | hal_ws_avatar.cpp, maipai_avatar_core.h |

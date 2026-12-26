# How it works: Lights and screen notices

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `lights-and-notices`. Systems: `lights`, `screen`, `anim`. Status: partial. Checked against the code of 2026-11-25.

The 12 side lights (two bars of 6) and the top banner say what the robot is doing when the face cannot. A cause starts each light or notice: the wake word, a timer, a remote controller, the battery gauge, a lost hub link, an update, or a setup step. The unit code writes the ring or posts to the banner at once. Nothing decides between two writers. There is no claim table in the firmware: each writer follows its own skip rules. The banner is different. It has one queue with priorities (privacy cues first, then notices, then captions), a 1.5 s minimum show time, and a strip of glyphs on the right. The face itself is another page.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Ring hardware: 12 pixels on the IO expander, one recursive lock, a shadow copy of what the unit last set, a cue overlay that `leds_cue_off` removes, and a dim amber stand-in for black while the hub is down | `lights.ring` | `fw:main/hal/hal_io_expander.cpp:26`, `fw:main/hal/hal_io_expander.cpp:125`, `fw:main/hal/hal_io_expander.cpp:151`, `fw:main/hal/hal_mcp.cpp:500` | shipped | none read-only: no tool reads the ring |
| Who writes the ring today: listening light, remote tint, timer ring, setup patterns, low battery light, games, beat dance, host `self.robot.set_led_colors`. Skips: the listening light yields to a ringing timer, the remote tint to the listening light, setup patterns to a ringing timer | `lights.claims` | `fw:main/hal/maipai_listen.cc:137`, `fw:main/hal/maipai_remote.cc:100`, `fw:main/hal/maipai_timers.cc:87`, `fw:main/hal/maipai_ui_lights.h:85`, `fw:main/hal/maipai_daily.cc:88` | design | none read-only: the rule is in code, with no table to read |
| Listening light: breathing ring, default on, color 40c0ff, brightness off, dim or normal | `lights.ring` | `fw:main/hal/maipai_listen_core.h:42`, `fw:main/hal/maipai_listen_core.h:183`, `fw:main/hal/maipai_listen.cc:141` | shipped | none read-only: log line `listening cues ready` (tag `maipai_listen`) shows only the start |
| Setup and system light patterns (cyan, white, amber; a day cap of 60 percent and a night cap of 20; nothing blinks faster than 3 a second) for the connect, Wi-Fi, adopting and update screens (the table has all of them) | `lights.ring` | `fw:main/hal/maipai_ui_lights_core.h:18`, `fw:main/hal/maipai_ui_lights.h:65`, `fw:main/hal/maipai_setupqr.cc:167` | partial | `self.logs.read` line `lights: pattern N starts` (tag `MAIPAI-SETUPQR`). Only the setup screens call it; the update cover does not (`fw:main/hal/maipai_update.cc` has no light call) |
| Host ring service: one look at a time from the facts (live cue, camera cue, needs-you, asleep, dark room), written through `self.robot.set_led_color` | `lights.host_service`, `lights.host_renderer` | `host/maipai_body/bodies/stackchan/light_service.py:1`, `host/maipai_body/bodies/stackchan/ring_indicator.py:1`, `host/maipai_body/bodies/stackchan/light_wiring.py:1` | shipped | none read-only: host log only. The unit has no ring read tool |
| Banner row and strip: one 312 by 26 pixel row at the top (y 0 to 27 is reserved), messages with a tag and priority, a marquee for long text, a strip of glyphs on the right: mic, face seen, camera, remote, battery, Wi-Fi | `screen.banner`, `anim.banner` | `fw:main/hal/maipai_banner_core.h:42`, `fw:main/hal/maipai_banner_core.h:75`, `fw:main/hal/maipai_banner.cc:612`, `fw:main/hal/maipai_banner_tools.cc:28` | shipped | none read-only: `self.banner.set` and `self.banner.face_seen` change the screen. Both exist in the nofont ELF |
| Covers: boot cover with the link glyph and ring, update cover (percent, refused, installed), adoption cover (adopting, wifi, finding, adopted, fail in six languages), lock screen | `screen.covers` | `fw:main/hal/board/stackchan_display.cc:831`, `fw:main/hal/board/stackchan_display.cc:868`, `fw:main/hal/board/stackchan_display.cc:906`, `fw:main/hal/maipai_cover_core.h:16`, `fw:main/hal/maipai_lock.cc:352` | shipped | `self.logs.read` line `Adopting cover shown (<state>)` (tag `MAIPAI-SETUPQR`). `self.system.show_cover` is absent from the nofont image (dev capture is off) |
| Away notice: after 10 minutes without the hub the banner says "Can't reach Home" for 20 s at the privacy priority, then every 30 minutes; the unit queues event `ws_away_notice` with `away_s`. A steady Connecting or Offline banner and the amber ring show before that | `screen.banner`, `link.host_state` | `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:557`, `fw:main/hal/maipai_reconnect_core.h:53`, `fw:main/hal/board/stackchan_display.cc:2213`, `fw:main/hal/board/stackchan_display.cc:745` | shipped | `self.logs.read` line `link look: N -> M (0 up, 1 connecting, 2 offline, 3 waiting for approval)` (tag `StackChanAvatarDisplay`) |
| Low battery notice and light (T06): words with the level at 10 and 5 percent in the banner for 6 s, amber light at 20 or less, pulsing amber at 10 or less, green while a cable charges a battery at 20 or less | `power.ladder`, `screen.banner` | `fw:main/hal/maipai_battery_core.h:104`, `fw:main/hal/maipai_battery_core.h:121`, `fw:main/hal/maipai_daily.cc:60` | shipped | `self.logs.read` line `battery N percent: ask` or `sleep` (tag `MAIPAI-DAILY`); numbers on the Battery page |
| Brightness: `saved` is the person's level, `live` is what shows. The host dims with `self.screen.set_brightness`, which is live only. A touch, shake, tilt, lift, camera use or wake word restores a dim screen to `saved` | `screen.owner` | `fw:main/hal/maipai_screen.cc:67`, `fw:main/hal/maipai_screen.cc:159`, `fw:xiaozhi-esp32/main/mcp_server.cc:69` | shipped | `self.logs.read` line `screen was dim (L, saved S): restored on <why>` (tag `MAIPAI-SCREEN`). `self.screen.get_level` answers `saved` and `live` but is not on the lab list |

## Known gaps

- The ring has no claim table. At least eight code paths write it, and `fw:main/hal/maipai_daily.cc:88` paints the low-battery color with `showRgbColor`, which overwrites the shadow and whatever the host or a game set. `host/maipai_body/bodies/stackchan/light_service.py:5` calls itself the only writer of the ring, which is true of the host and not of the unit.
- `fw:main/hal/maipai_ui_lights.h:7` and `:21` say the camera cue is pink on the ring. The camera cue in the firmware is a banner glyph or a corner glyph only (`fw:main/hal/board/stackchan_display.cc:2268`); no code paints the ring pink. Pink comes only from the host service.
- The low-battery light is amber only. The comment at `fw:main/hal/maipai_daily.cc:81` says "amber, red, or green"; `mb_led_color` never returns red (`fw:main/hal/maipai_battery_core.h:121`).
- The update cover shows no light pattern although `UPDATE_PROGRESS`, `UPDATE_DONE` and `UPDATE_FAILED` exist in `fw:main/hal/maipai_ui_lights_core.h:47`. Only `fw:main/hal/maipai_setupqr.cc` calls `maipai_ui_lights_show`.
- The strip glyphs for face seen and for battery and Wi-Fi are off by default. `status_icons` defaults to 0 (`fw:main/hal/maipai_prefs_core.h:97`); only mic, camera and remote are always on (`fw:main/hal/maipai_banner_core.h:79`).

## Unproven

- UNPROVEN: the physical order of the 12 pixels across the two bars. The code says "unverified" (`fw:main/hal/maipai_ui_lights.h:24`). Deciding check: call `self.robot.set_led_colors` with only `led_0` lit and look at which side lights.
- UNPROVEN: that the 10 minute away notice shows on a real unit. Deciding check: `self.logs.read` after 10 minutes with the hub off, expect the Can't reach Home notice and the event `ws_away_notice` in the host log.
- UNPROVEN: the pieces above were checked before HS01 landed (2026-11-25). HS01 adds a hearing icon and a speaking icon to the top status row. Deciding check: read `firmware/patches/HS01-hearing-and-speaking-icons-in-the-status-row.patch` and add its row to the pieces.

## From the code

Everything below is read from the code on each run.

Unit tools (20): `self.banner.set`, `self.bench.show_away_notice`, `self.brain.state`, `self.card.clear`, `self.lock.bench_key`, `self.lock.bench_touch`, `self.lock.clear`, `self.lock.config`, `self.lock.now`, `self.lock.set`, `self.lock.status`, `self.remote.action`, `self.remote.history`, `self.remote.say`, `self.remote.say_status`, `self.remote.session`, `self.robot.set_led_colors`, `self.screen.bench_touch`, `self.screen.get_level`, `self.speech.health`.

Build switches its patches add (3): `CONFIG_MAIPAI_BANNER_ROW`, `CONFIG_MAIPAI_LOCK`, `CONFIG_MAIPAI_STOCK_STATUS_BAR`.

Firmware files its patches touch (70; the number is how many patches): `firmware/main/hal/maipai_banner.cc` (14), `firmware/main/hal/board/stackchan_display.cc` (9), `firmware/main/hal/maipai_banner.h` (8), `firmware/main/hal/maipai_banner_core.h` (8), `firmware/main/hal/maipai_hearspeak_core.h` (8), `firmware/main/hal/hal_mcp.cpp` (7), `firmware/main/hal/maipai_lock_core.h` (6), `firmware/main/hal/maipai_lock.cc` (5), `firmware/main/hal/board/stackchan_display.h` (4), `firmware/main/Kconfig.projbuild` (3), `firmware/main/hal/board/hal_bridge.h` (3), `firmware/main/hal/board/stackchan_camera.cc` (3), `firmware/main/hal/hal.cpp` (3), `firmware/main/hal/maipai_fx.cc` (3), `firmware/main/hal/maipai_hearspeak.cc` (3), `firmware/main/hal/maipai_prefs_core.h` (3), `firmware/main/hal/maipai_remote.cc` (3), `firmware/main/hal/maipai_screen.cc` (3), `firmware/xiaozhi-esp32/main/mcp_server.cc` (3), `firmware/main/hal/board/stackchan.cc` (2) and 50 more.

## Patches

42 of 650 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `A01` | A01-per-pixel-led-tool | hal_mcp.cpp |
| patch `C02` | C02-connecting-screen-and-boot-ring | stackchan_display.cc, stackchan_display.h |
| patch `R03` | R03-link-looks | hal_bridge.h, stackchan.cc, stackchan_display.cc, stackchan_display.h and 2 more |
| patch `W01` | W01-screen-wake-and-saved-level | hal_bridge.cc, stackchan.cc, stackchan_display.cc, hal_imu.cpp and 8 more |
| patch `TB05` | TB05-visible-remote-control | hal_mcp.cpp, maipai_remote.cc, maipai_remote.h, maipai_remote_core.h and 1 more |
| patch `N01` | N01-banner-row-and-subtitles | Kconfig.projbuild, maipai_banner.cc, maipai_banner.h, maipai_banner_core.h and 5 more |
| patch `N02` | N02-banner-row-messages | stackchan_display.cc, stackchan_display.h, maipai_face.cc, maipai_fx.cc and 4 more |
| patch `N03` | N03-remove-stock-status-bar | CMakeLists.txt, Kconfig.projbuild, hal.cpp |
| patch `FI01` | FI01-banner-parts-only-while-shown | maipai_banner.cc |
| patch `O02` | O02-overlays-leave-text-zones-and-eyes | maipai_banner.cc, maipai_banner.h, maipai_fx.cc, maipai_look_core.h |
| patch `UI04` | UI04-status-icons-banner-events-pref-face-style | stackchan_display.cc, maipai_banner.cc, maipai_banner.h, maipai_banner_core.h and 6 more |
| patch `UI07` | UI07-remote-chip-short-text-status-never-covers-it | maipai_banner.cc, maipai_banner_core.h |
| patch `UI10` | UI10-remote-banner-one-fill | maipai_banner.cc |
| patch `LK01` | LK01-lock-core | maipai_lock_core.h |
| patch `LK02` | LK02-lock-state-tools-and-lock-screen | Kconfig.projbuild, hal_bridge.h, stackchan_display.cc, stackchan_display.h and 7 more |
| patch `LK03` | LK03-lock-enforcement-and-more-screen-lock-button | maipai_games.cc, maipai_more.cc, maipai_pages.cc, maipai_pages_unit.cc and 4 more |
| patch `QS01` | QS01-quick-settings-padding-and-no-wifi-glyph-on-wifi-screens | stackchan_display.cc, maipai_banner.cc, maipai_banner.h |
| patch `SF13` | SF13-lock-lockout-survives-restart | maipai_lock.cc, maipai_lock_core.h |
| patch `SF16` | SF16-lock-fail-count-survives-restart | maipai_lock.cc, maipai_lock_core.h |
| patch `SF19` | SF19-banner-cut-slider-save-timer-mute | maipai_banner_core.h, maipai_pages_unit.cc |
| patch `SF53` | SF53-auto-lock-off-1-15 | maipai_apps_core.h, maipai_lock.cc, maipai_lock_core.h |
| patch `SF73` | SF73-away-notice-takes-the-banner-row | hal_bridge.h, stackchan_display.cc, maipai_powerprobe.cc, websocket_protocol.cc |
| patch `SF97` | SF97-banner-note-from-the-host | maipai_banner_core.h, maipai_banner_tools.cc |
| patch `SF104` | SF104-review-fix-keypad-pause | maipai_lock.cc, maipai_lock_core.h |
| patch `SF106` | SF106-review-fix-locked-unit-keeps-network-setup | maipai_lock_gate_core.h, mcp_server.cc |
| patch `UX13g` | UX13g-lock-keypad-at-finger-size | maipai_lock_core.h |
| patch `SF121` | SF121-caption-only-reply-keeps-its-hold | maipai_banner_core.h |
| patch `UX36` | UX36-first-boot-ui | maipai_boot_ui.h, maipai_boot_ui_core.h, maipai_ui_kit.h, maipai_ui_motion_core.h |
| patch `UX38` | UX38-setup-lights | maipai_ui_lights.h, maipai_ui_lights_core.h |
| patch `UX37` | UX37-update-wording-and-channel | maipai_boot_ui.h, maipai_boot_ui_core.h |
| patch `HS01` | HS01-hearing-and-speaking-icons-in-the-status-row | hal_mcp.cpp, maipai_banner.cc, maipai_banner.h, maipai_banner_core.h and 3 more |
| patch `HS02` | HS02-four-colored-top-icons-camera-face-mic-speaker | stackchan_camera.cc, stackchan_display.cc, maipai_banner.cc, maipai_banner.h and 8 more |
| patch `HS03` | HS03-camera-icon-pictogram-and-shutter-flash | stackchan_camera.cc, maipai_banner.cc, maipai_banner.h, maipai_hearspeak_core.h and 1 more |
| patch `HS04` | HS04-icon-colors-are-the-ring-colors | maipai_hearspeak_core.h |
| patch `HS05` | HS05-brain-icon-green-listening-amber-battery | maipai_banner.cc, maipai_banner.h, maipai_banner_core.h, maipai_hearspeak.cc and 3 more |
| patch `HS06` | HS06-green-dot-more-noticeable | maipai_hearspeak_core.h |
| patch `HS07` | HS07-face-finding-frames-are-not-camera-pictures | stackchan_camera.cc, maipai_hearspeak_core.h, mcp_server.cc |
| patch `HS08` | HS08-ai-icon-is-a-chip | maipai_banner.cc |
| patch `HS09` | HS09-wifi-icon-clear-of-the-status-dot | maipai_banner.cc |
| patch `HS10` | HS10-top-row-ink-follows-face-background | maipai_banner.cc, maipai_hearspeak_core.h |
| patch `C02` | C02-battery-status-names-the-cable | hal_mcp.cpp |
| patch `AC01` | AC01-notice-card-replaces-and-names-its-kind | reminder_view.hpp, hal.cpp, hal_mcp.cpp |

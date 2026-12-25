# How it works: Timers, clock and sounds

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `timers-and-sounds`. Systems: `timers`, `speech`. Status: shipped. Checked against the code of 2026-11-25.

The robot keeps its own timers and alarms, so a ring needs no network. The host or a person sets one; the unit saves the list in flash and rings it. A ring chimes at once and every 8 seconds, stops by itself after 60 seconds, and ends on a touch, the stop word or `self.timer.stop`. A snooze works for 2 minutes after the ring. Every sound the unit makes goes through one gate, the sound policy, which checks on, mute, night and the quiet schedule. The clock face shows when the unit has been idle long enough or when the host asks. The hourly chime is off until turned on and never sounds in quiet hours.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Timer and alarm list: 8 active, at most 86400 s, saved as one flash record | `timers.list` | `fw:main/hal/maipai_timers_core.h:18`, `fw:main/hal/maipai_timers.cc:75`, `fw:main/hal/hal_mcp.cpp:653`, `host/tests/firmware/timers_core_test.c` | shipped | `self.logs.read` line `MAIPAI-TIMERS: loaded N timer(s)`. `self.timer.list` is not on the lab host list. |
| Ring, stop, snooze: chime every 8 s, ends after 60 s, a ring up to 600 s late still rings after a restart | `timers.ring` | `fw:main/hal/maipai_timers_core.h:22`, `fw:main/hal/maipai_timers.cc:113`, `fw:main/hal/maipai_timers.cc:136`, `fw:main/hal/hal_mcp.cpp:688` | shipped | `self.logs.read` lines `MAIPAI-TIMERS: ring: timer N "label"` and `MAIPAI-TIMERS: ring ended by <how>`. |
| Timer chips on the face (up to 4, soonest first) | `anim.clock_face` | `fw:main/hal/maipai_face_timers_core.h:13`, `fw:main/hal/maipai_face.cc` | shipped | none read-only: needs a timer set first (`self.timer.set` changes state). |
| Clock face: shows when idle or when asked, never over a privacy look or a ring; `self.face.show_clock` 1 to 3600 s | `anim.clock_face` | `fw:main/hal/maipai_face_clock_core.h:114`, `fw:main/hal/maipai_face.cc:613` | shipped | none read-only: `self.face.show_clock` changes state. |
| Clock page styles: 3 (digits, ring, date and time), a tap cycles them, saved across restarts | `anim.pages` | `fw:main/hal/maipai_pages_core.h:892`, `fw:main/hal/maipai_face.cc:577`, `host/tests/test_clock_styles.py`, `docs/design/clock-styles.md` | shipped | none read-only: no read tool returns the clock style. |
| Sound cues: 12 named sounds, play counts, refused counts | `speech.policy` | `fw:main/hal/maipai_sounds_core.h:17`, `fw:main/hal/maipai_sounds.cc:484`, `fw:main/hal/maipai_sounds.cc:599` | shipped | `self.audio.sound_info` fields `played`, `refused`, `enabled`, `muted`. |
| Offline clips: 16 in the image, plus pack clips | `speech.policy`, `speech.earcons` | `fw:main/hal/maipai_sounds.cc:599`, `fw:main/hal/maipai_phrasepack.cc`, `host/maipai_body/phrase_packs.py` | shipped | `self.audio.sound_info` fields `clips_present`, `clips_total` (16), `clips_played`, `clips_missing`, `pack_clips`. |
| Night and quiet hours: schedule with days, Quiet now, host dark flag | `speech.policy` | `fw:main/hal/maipai_sounds_core.h:101`, `fw:main/hal/maipai_sounds_core.h:113`, `fw:main/hal/maipai_sounds.cc:518`, `fw:main/hal/maipai_sounds.cc:579` | shipped | `self.audio.sound_info` fields `quiet_from`, `quiet_to`, `quiet_days`, `quiet_now`, `night`, `night_ok`. |
| Hourly chime: off by default, quiet 22:00 to 07:00 when no window is set | `speech.policy` | `fw:main/hal/maipai_hourly_core.h:16`, `fw:main/hal/maipai_daily.cc:128`, `fw:main/hal/maipai_daily.cc:275` | partial | none read-only: `self.audio.hourly_chime` sets the switch; its build switch is `CONFIG_MAIPAI_HOURLY_CHIME`. |

## What the `self.audio.sound_info` fields mean

`enabled`: sounds on. `night_ok`: sounds also at night. `muted`: the hard mute. `mute_hook`: the answer of `maipai_muted()`. `quiet_from` and `quiet_to`: minutes of the local day, -1 for none. `quiet_days`: bit mask, Sunday is 1, 127 is every day. `quiet_now`: quiet until turned off. `night`: true when quiet hours, Quiet now or the host dark flag apply. `volume_now` and `volume_saved`: the codec volume and the flash value, -1 for none. `played` and `refused`: counts since boot. Source: `fw:main/hal/maipai_sounds.cc:599`.

## Known gaps

- The play_sound description lists 12 names, but the build has only success, popup, vibration, exclamation, low_battery and offline (`fw:main/hal/maipai_sounds.cc:484`).
- Quiet now silences the hourly chime and the cue sounds; alarms and timers still ring (`fw:main/hal/maipai_sounds.cc:518`).
- The host trusts the `dark` flag only while Home is connected (`fw:main/hal/maipai_sounds_core.h:115`).
- The hourly chime ignores "sounds at night are fine" on purpose (`fw:main/hal/maipai_hourly_core.h:7`).

## Unproven

- UNPROVEN: the hourly chime switch is built into image 12524. Deciding check: call `self.audio.hourly_chime`; a "tool not found" answer means no.
- UNPROVEN: what `self.robot.create_reminder` does with the timer list. Deciding check: read `fw:main/hal/hal_mcp.cpp:518`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.audio.sound_info`: `enabled`, `volume_now`, `quiet_now`, `clips_present`, `clips_total`, `refused`

## From the code

Everything below is read from the code on each run.

Unit tools (23): `self.audio.hourly_chime`, `self.audio.last_sounds`, `self.audio.notify`, `self.audio.play_sound`, `self.audio.quiet_now`, `self.audio.set_sound_policy`, `self.audio.sound_info`, `self.clock.get`, `self.clock.set`, `self.clock.set_zone`, `self.clock.zones`, `self.face.show_clock`, `self.page.clock_style`, `self.robot.create_reminder`, `self.robot.get_reminders`, `self.robot.stop_reminder`, `self.shortcuts.set`, `self.timer.alarm`, `self.timer.cancel`, `self.timer.list`, `self.timer.set`, `self.timer.snooze`, `self.timer.stop`.

Build switches its patches add (4): `CONFIG_MAIPAI_FACE_CLOCK`, `CONFIG_MAIPAI_FACE_TIMERS`, `CONFIG_MAIPAI_HOURLY_CHIME`, `CONFIG_MAIPAI_TZ`.

Settings keys (9): `robot.night.mode`, `household.quiet_hours.from`, `household.quiet_hours.to`, `household.quiet_hours.days`, `household.quiet_hours.enabled`, `household.quiet_hours.now`, `robot.timers.enabled`, `robot.sounds.enabled`, `robot.sounds.night`.

Firmware files its patches touch (54; the number is how many patches): `firmware/main/hal/maipai_pages.cc` (14), `firmware/main/hal/maipai_pages_core.h` (12), `firmware/main/hal/maipai_sounds.cc` (11), `firmware/main/hal/maipai_pages_unit.cc` (7), `firmware/main/hal/maipai_face.cc` (5), `firmware/main/Kconfig.projbuild` (4), `firmware/main/hal/hal_mcp.cpp` (4), `firmware/main/hal/maipai_daily.cc` (4), `firmware/main/hal/maipai_pages.h` (4), `firmware/main/hal/maipai_sounds.h` (4), `firmware/main/hal/maipai_sounds_core.h` (4), `firmware/main/hal/board/hal_bridge.h` (3), `firmware/main/hal/maipai_face.h` (3), `firmware/main/hal/maipai_face_core.h` (3), `firmware/main/hal/maipai_games.cc` (3), `firmware/main/hal/maipai_timers.cc` (3), `firmware/main/hal/board/hal_bridge.cc` (2), `firmware/main/hal/board/stackchan_camera.cc` (2), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/main/hal/maipai_gesture_core.h` (2) and 34 more.

## Patches

38 of 648 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `090` | 090-timers-core | maipai_timers_core.h |
| patch `115` | 115-sounds-core | maipai_sounds_core.h |
| patch `091` | 091-timers-device | hal_bridge.h, stackchan.cc, device_events.h, hal.cpp and 3 more |
| patch `092` | 092-timer-tools | hal_mcp.cpp |
| patch `094` | 094-timer-stop-word | hal_bridge.cc, hal_bridge.h, maipai_timers.cc, application.cc |
| patch `116` | 116-sound-policy-tools | hal_mcp.cpp, maipai_sounds.cc, maipai_sounds.h |
| patch `117` | 117-audio-notify-tool | maipai_sounds.cc |
| patch `F04` | F04-face-clock | Kconfig.projbuild, stackchan_display.cc, maipai_face.cc, maipai_face.h and 1 more |
| patch `F06` | F06-face-timer-countdowns | Kconfig.projbuild, maipai_face.cc, maipai_face_timers_core.h, maipai_timers.cc and 1 more |
| patch `T02` | T02-hourly-chime-quiet-hours | Kconfig.projbuild, maipai_daily.cc, maipai_hourly_core.h, maipai_sounds.cc and 1 more |
| patch `T04` | T04-quiet-reconnect-offline-tone | maipai_daily.cc, maipai_daily.h, maipai_link_quiet_core.h, maipai_sounds.cc and 2 more |
| patch `U03` | U03-time-zone-picker | Kconfig.projbuild, stackchan_display.cc, hal_mcp.cpp, maipai_more.cc and 5 more |
| patch `Y02` | Y02-find-my-robot-overrides-mute | maipai_sounds.cc, maipai_sounds_core.h |
| patch `Y04` | Y04-find-and-game-screen-cues | maipai_games.cc, maipai_sounds.cc |
| patch `TC04` | TC04-remote-cue-sound-light-setting-look | maipai_remote_core.h |
| patch `SF52` | SF52-quiet-schedule-days-and-quiet-now | maipai_sounds.cc, maipai_sounds_core.h |
| patch `SF54` | SF54-sound-info-volume-now-and-saved | maipai_sounds.cc |
| patch `SF60` | SF60-sound-info-volume-now-from-the-codec | maipai_sounds.cc |
| patch `UX14` | UX14-clock-styles-tap-and-sleep-sign | maipai_pages.cc, maipai_pages.h, maipai_pages_core.h |
| patch `UX14b` | UX14b-clock-flip-on-the-card-tween | maipai_pages.cc |
| patch `SF81` | SF81-clock-style-three-values-saved-and-asleep | maipai_face.cc, maipai_face.h, maipai_face_core.h, maipai_pages_unit.cc |
| patch `UX13f` | UX13f-timers-and-alarms-at-finger-size | maipai_apps_core.h, maipai_pages.cc, maipai_pages_core.h |
| patch `EC01` | EC01-earcons-embedded-and-played | CMakeLists.txt, stackchan_camera.cc, maipai_daily.cc, maipai_earcon_core.h and 4 more |
| patch `EC03` | EC03-offline-look-data | maipai_offline_look_core.h |
| patch `UX14c` | UX14c-clock-tap-on-a-closed-page-does-nothing | maipai_pages.cc |
| patch `SF303` | SF303-clock-lower-and-larger | maipai_pages.cc, maipai_pages_core.h |
| patch `SF304` | SF304-clock-centered-whole-and-stays-up | maipai_pages.cc, maipai_pages_core.h |
| patch `SF305` | SF305-clock-vertically-centered | maipai_pages_core.h |
| patch `SF306` | SF306-clock-centered-in-the-band-and-style-tool | maipai_pages_core.h, maipai_pages_unit.cc |
| patch `SF307` | SF307-clock-style-changes-only-on-a-real-tap | maipai_gesture_core.h, maipai_pages.cc |
| patch `SF308` | SF308-clock-time-centered-in-ink-with-even-colon-gaps | maipai_pages.cc, maipai_pages_core.h |
| patch `SF309` | SF309-clock-desk-and-flip-styles-replace-date-and-time | maipai_face.cc, maipai_face_core.h, maipai_pages.cc, maipai_pages_core.h and 1 more |
| patch `SF310` | SF310-clock-color-and-digit-shape-choices | maipai_face.cc, maipai_face.h, maipai_face_core.h, maipai_pages.cc and 3 more |
| patch `SF313` | SF313-flip-clock-fixed-digit-slots-and-card-flip-on-change | maipai_pages.cc, maipai_pages_core.h |
| patch `SF314` | SF314-clock-look-is-chosen-in-the-server-app-no-style-change-on-the-robot | maipai_pages.cc, maipai_pages.h, maipai_pages_unit.cc |
| patch `SF315` | SF315-pages-loop-clock-face-shortcuts-and-page-dots-hide-after-2-s | maipai_gesture_core.h, maipai_pages.cc, maipai_pages_core.h |
| patch `SF316` | SF316-shortcuts-page-replaces-the-games-list-one-tap-rule-no-list-fling | hal_bridge.cc, hal_bridge.h, maipai_apps.cc, maipai_games.cc and 8 more |
| patch `SR01` | SR01-sound-reasons-and-full-once | stackchan_camera.cc, maipai_daily.cc, maipai_games.cc, maipai_grid.cc and 11 more |

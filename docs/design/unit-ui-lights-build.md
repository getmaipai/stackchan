# Light-bar patterns: how they are built and where firmware calls them

Status: BUILT ON THE HOST (2026-11-20), NOT RUN ON A UNIT. Patch `firmware/patches/UX38-setup-lights.patch` adds `maipai_ui_lights_core.h` (the table and the level math) and `maipai_ui_lights.h` (the driver). It is not on `firmware/patches/ORDER`; the firmware track puts it there with the call sites below. The design is `unit-ui-lights.md`; the data is `scripts/virtual-unit/lights_patterns.py`. The C table must equal that file, and `host/tests/test_ui_lights_core.py` fails on any difference.

## What was built

- **Table:** 17 rows, from one list (`MUL_ROWS`) that makes both the id enum and the const table. Id = the screen word and the state words (`MUL_ID_WIFI_SETUP_WAITING_FOR_THE_PHONE`). Fields: kind, color index (cyan, white, amber), period in ms, peak percent, fill in permille.
- **Level:** `mul_level(id, t_ms, light, mode)` returns 0 to 255. Mode day caps at 60 percent of full output (153), night scales the whole pattern so its top is 20 percent (51), quiet is always 0. `mul_level_fill` takes a fill from the caller (the update percent). Integer math, no float, no clock, no heap, no state.
- **Shapes:** pulse (smooth rise and fall; a period over 2 s makes one 600 ms pulse), steady (fades up in 600 ms), double (two 360 ms pulses in 900 ms, once), sweep (one light moves up in 600 ms, once), fill (lights fill from the base, a pulse rides on the filled part and never drops below 40 percent of the peak), off.
- **Driver:** `maipai_ui_lights_show(id, now_ms)`, `maipai_ui_lights_fill(permille)`, `maipai_ui_lights_stop()` and `maipai_ui_lights_tick(now_ms, showing)` for the 15 Hz timer. One paint at most every 66 ms, and none when the levels did not change. It paints nothing while the screen is not showing, while a timer rings (`maipai_timers_ringing`), while the camera cue shows, or in full quiet (`maipai_quiet`). Night comes from `maipai_sounds_gate("popup", &night)`, the rule the listening light uses.

## Numbers

| Item | Value |
|---|---|
| Fastest pattern, measured | 3 changes of direction in any second (the two-pulse found and success cues, once); every other pattern 2 or fewer |
| Day cap, night cap | 153 and 51 of 255 |
| Flash, host `-Os` (arm64) | core about 960 bytes of code and 146 bytes of table; estimate for the unit about 1.1 KB for the core and about 0.9 KB for the driver |
| Internal RAM | none in the core; 20 bytes of driver state; no task, no heap |
| Paints | at most 15 a second, one I2C transfer each, only when a level changed |

## Call sites (the firmware track edits these; this lane edits none)

Setup states are the names the firmware already uses. `show` is called on entering the state, `stop` on leaving the screen.

| Screen state | Call |
|---|---|
| `unadopted_no_usb` (Connect to computer, waiting) | `show(MUL_ID_CONNECT_COMPUTER_WAITING)` |
| `unadopted_usb_connected` | `show(MUL_ID_CONNECT_COMPUTER_FOUND)`, then when `mul_once_ms` has passed `show(MUL_ID_CONNECT_COMPUTER_COMPUTER_CONNECTED)` |
| `adopted_needs_wifi` (Wi-Fi setup, waiting for the phone) | `show(MUL_ID_WIFI_SETUP_WAITING_FOR_THE_PHONE)` |
| `phone_joined` | `show(MUL_ID_WIFI_SETUP_PHONE_JOINED)` |
| `adopted_joining` | `show(MUL_ID_WIFI_SETUP_PHONE_JOINED)` (steady until the result) |
| `adopted_wifi_failed` | `show(MUL_ID_WIFI_SETUP_JOIN_FAILED)`, then after one pulse (about 600 ms) back to the waiting pulse |
| `adopted_online` (success) | `show(MUL_ID_WIFI_SETUP_JOINED_WI_FI)`, then `stop()` after `mul_once_ms` |
| Adopting step 1 to 4 | `show(MUL_ID_ADOPTING_STEP_1_OF_4)` then `fill(250)`, `fill(500)`, `fill(750)`, `fill(1000)` as the steps arrive; or `show` the step id |
| Adopting done (hello) | `show(MUL_ID_ADOPTING_DONE)`, then `stop()` |
| Update progress | `show(MUL_ID_UPDATE_PROGRESS)` once, then `fill(percent * 10)` on each progress event |
| Update done | `show(MUL_ID_UPDATE_DONE)`, then `stop()` |
| Update failed | `show(MUL_ID_UPDATE_FAILED)` |
| Boot, Reset confirm | `stop()` (the table rows are off; a caller that wants the row may `show` it) |

`show` with the id that already runs keeps its place; to replay a once pattern call `stop()` first. A fill never retreats, so a repeated or lower step keeps the bar where it was and a failed step uses the amber pulse.

## What the firmware track still has to add

1. **`hal_bridge::leds_cue_lights(const uint8_t rgb[12][3])`**: the twelve-color sibling of `leds_cue` (patch TB01, `hal_io_expander.cpp`): same lock, same shadow rule, one `refreshLeds`. `leds_cue` sets one color on all twelve, which is enough for pulse, steady and double, but a fill and a sweep need a level per light.
2. **`bool maipai_camera_cue_active()`**: one line in the camera cue patch (T05), true while the pink cue shows. No such check exists today (`monitor_cue_begin` only starts the cue), so without it the driver could paint over pink.
3. **The 15 Hz timer** that calls `maipai_ui_lights_tick(now_ms, screen_showing)`, and the include of `maipai_ui_lights.h` in the screen files.
4. **Pixel order:** `MAIPAI_UI_LIGHTS_PIXEL(bar, i)` assumes pixels 0 to 5 are the first bar and 6 to 11 the second, both from the base up. The order is unverified (`docs/dev/draft-names.md`). Check the fill on a unit and change that one line.
5. **Hard light mute:** no light-only mute exists in the patches. Mute silences sound only (TB01); full quiet turns every cue off and is the one the driver follows.

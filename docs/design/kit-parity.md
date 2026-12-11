# Kit face parity (slice S5 of the kit-only plan)

The robot's face is the assembled kit character and nothing else. This page lists what the kit face must do before the old face is deleted (slice S6), how each item is triggered, what a pass looks like, and where it was proven. Proof comes from two places: the virtual unit (the host renderer, which runs the unit's own display code) and the bench (the real robot). An item is not done until the column for its place says PASS with a log or screenshot.

Status key: PASS (shown with evidence), FAIL (cause named), NOT RUN, CORE ONLY (the pure core is tested on the host, the screen path is not).

| # | Item | How to trigger | Expected | Pass rule | Virtual unit | Bench |
|---|---|---|---|---|---|---|
| 1 | First boot, nothing installed | Boot with an empty asset store | The base kit installs itself from the app image and the default recipe (Big eyes) composes and shows. After SF213, the first frame of a saved recipe persists across reboot; the Big eyes first frame remains a const in the image. If the install fails the recipe is still composed from the kit in the image (SF240). | `self.character.status` reports state ready and kit_bytes above 0 within 60 s; the face on screen is Big eyes neutral | PASS for the compose and fallback choice (`TestBootFallback` in `test_vu_kit_real.py`, empty store); install path NOT RUN | NOT RUN |
| 2 | Reset | Factory reset, then boot | The kit stays, the saved recipe is gone, Big eyes shows again. A kit that cannot compose it (an older pack) falls back to the kit in the image (SF240) | status mode kit, saved false, frames ready | PASS for the older-pack case (`TestBootFallback`); reset path NOT RUN | NOT RUN |
| 3 | Blink | Idle on a neutral face for 30 s | A 160 ms blink every 2.5 to 6 s, never over happy, muted, quiet, camera off or error | `blinks` rises by 5 to 12 in 30 s; `blink_why` is ok | PASS (`test_vu_kit_real.py`) | PASS on SF185 (blinks 40 in the lab) |
| 4 | Speaking | Status speaking while audio plays | The speaking frame (open mouth) shows and ends when speech ends | `pose` is speaking while on, back to the emotion frame within 300 ms of the end | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 5 | Listening, thinking | Status listening; `self.face.thinking` on | Listening eyes and raised brows; the thinking pose | `pose` names match | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 6 | The 29 emotions | `SetEmotion` for each enum value and `show_named` for each name | The frame of the table (emotion name to frame, aliases the same frame); unknown name logs and shows neutral | `want` names the table frame for every name | CORE ONLY | NOT RUN |
| 7 | Motion | angry, shocked (shake), laughing, joy, excited (bounce), crying (tears) | The image moves by the table's steps once, then returns to 0; the tear frames cycle every 250 ms | image offset is 0 after the motion; no residue on the next frame | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 8 | Mute | Tap the mic switch zone (tap turns it on) | The muted frame shows (flat mouth); hold 500 ms turns it off | pose muted while on, restored after | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 9 | Camera off | Tap the camera switch zone | The camera_off frame (closed eyes) | pose camera_off | NOT RUN | NOT RUN |
| 10 | Full quiet | Tap the quiet switch zone | The quiet frame (sleepy poses with bars) | pose quiet | NOT RUN | NOT RUN |
| 11 | Error | Fatal device error; Wi-Fi or Home lost for 60 s | The error frame while the state holds | `pose` error, then recovery | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 12 | Timer and clock overlays | Ring a timer; show the clock | The kit face is covered by the screen and comes back | `pose` returns to the pre-overlay frame | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 13 | Headless avatar | Kit ready | No stock eyes, mouth, extras or thinking dots exist while the kit face owns the screen | LVGL object count drops by the stock objects (10 eye objects, 2 mouth objects, extras); back to the boot count when the kit is cleared | PASS (`test_vu_kit_real.py`) | NOT RUN |
| 14 | Install a bigger pack | Install the 40,700 byte kit, then set a recipe | Install finishes, 12 base frames and the emotion frames compose, the status shows 39 frames | `internal_big_min` at or above 24,000; free PSRAM above 6,000,000; the install leaves `internal_min` within 3 KB of before (SF196) | NOT RUN | NOT RUN |
| 15 | Kit newer than the unit | Install a pack with header byte 6 above 10 | The unit refuses it with the plain "newer version" error and keeps the current face | status error text; face unchanged | CORE ONLY | NOT RUN |
| 16 | Crash report | Panic, then reconnect | The hello carries `last_crash`; `self.system.crash_info` answers it | one JSON line in the host log | NOT RUN | NOT RUN |
| 17 | Planned restart | Restart through the app | The camera is held in reset and GPIO45 reads low in download mode; the unit boots back without a power cycle | boots; GPIO45 low | NOT RUN | NOT RUN |
| 18 | Older kit in the store (SF240) | Boot with a kit whose parts or version cannot show the default or saved recipe (the bigeye part missing, a newer version, damaged, or no kit) | (SF240, changed by SF273: the unit has no embedded kit, so there is no fallback compose) The plain first frames stay on screen and status reports the plain error, and kit_version stays the stored kit's so the host installs its newer pack; a later boot with the right kit says source default | state ready, frames 39, source fallback, error names the reason, eyes lit on the screen | PASS (`TestBootFallback`: old pack, no kit, newer kit, damaged kit; the eye band holds more than 4,000 white pixels (5,760 measured)) | NOT RUN |

Notes. The virtual unit's renderer draws the stock avatar with the unit's real classes but models the kit face with the pure cores (`maipai_kitface_core.h`). Items 1, 2, 14 and 18 also need the base kit boot and asset path. The renderer's `kitreal boot STORE_PACK|none` command runs the unit's fallback decision (`maipai_kitfallback_core.h`) and the real frame composer for them; the store read, the install and the flash writes are not in the renderer, so the bench is still the proof for those.

## Running the real kit face in the simulator

Build the optional mode with `MAIPAI_RENDER_KITREAL=1` and the firmware folder that supplies the kit-face source:

```sh
MAIPAI_FW_TREE=<tree>/firmware MAIPAI_RENDER_KITREAL=1 \
  bash scripts/fw-face-render/build.sh .runs/kitreal-build
```

Start `.runs/kitreal-build/render` and send one command per line. `kitreal bootframe` runs the unit boot path for a fresh robot without composing; after `advance 300`, `shown` is neutral and the PNG must match the committed neutral RLE16 blob. `kitreal compose PACK IDS PAL` takes the pack path, 13 comma-separated part ids, and 17 comma-separated six-digit RGB colors. `kitreal boot STORE_PACK` (a path, or `none` for an empty store) is the unit's boot look: the base recipe from that pack, then from the kit in the app image when the pack cannot show it (patch SF240); it answers source, which kit was used, the reason and the frames. The controls are `emotion N`, `named NAME HOLD_MS`, `speaking 0|1`, `listening 0|1`, `thinking 0|1`, `error 0|1`, `privacy BITS`, `timer 0|1`, `clock 0|1`, `force NAME HOLD_MS`, `clear`, `status`, `objects`, and `snap PATH`. Use the renderer's `advance MS` command to step the fake clock and run the face timer.

Example session (the ids and palette come from the `oval` recipe in `base-kit-recipes.json`):

```text
kitreal compose docs/design/base-kit.mpk2 <13 ids> <17 colors>
advance 200
kitreal status
kitreal emotion 2
advance 150
kitreal status
kitreal snap .runs/kitreal-angry.png
```

## Big eyes against the old face

Big eyes (`bigeyes`) is the default recipe and draws the Big eyes face from kit parts (`docs/design/character-recipe.md`, "Calm faces"). The old and new faces were rendered through the virtual unit and compared pixel by pixel after the best integer shift of the old frame (the old face drifts its eyes by a few pixels). Pictures: `docs/dev/bigeyes-parity/` (old, new and difference side by side, plus tiled sheets).

| State | Differing pixels | Verdict |
|---|---:|---|
| neutral, listening, curious, confident | 1.4 to 1.7 percent | exact (edge pixels only; the unit's renderer has no anti-aliasing) |
| happy, laughing, joy, winking, loving, sleeping, sleepy, surprised, shocked, excited, muted, angry, sad, crying | 0.5 to 2.7 percent | exact shapes and colors, except: sleeping shows white arcs (the old ones were dim, the closed pose is shared with the blink and camera off frames); winking shows both eyes arched (no per-eye pose on kit parts); angry and sad draw their own tinted brows and frowns |
| thinking | 4.5 percent | exact eyes and brows; the three mouth dots are static |
| speaking | 3.7 percent | exact mouth pill and colors; the eyes sit a hair smaller from the speech motion (SF238) |
| content, funny, delicious | 3.8 to 4.2 percent | the kit poses give a happy arch where the old face showed the neutral eyes |
| tired, embarrassed, closing | 4.5 to 5.4 percent | tired shares the sad eye pose (blue, not dim); embarrassed and closing share the sleepy pose (closing was arcs on the old face) |
| quiet, confused, relaxed, cool, kissy, silly, dizzy | 5.7 to 10 percent | shared poses: quiet shows the sleepy eyes with the shared pause bars (the old face showed the sleeping arcs), confused, silly and dizzy the thinking eyes, relaxed, cool and kissy the half-closed eyes (the old face showed arcs or the neutral eyes) |
| camera off, blink, error | no old frame | closed arcs, closed arcs, worried eyes with the alert mark |

The shared poses are fixed by the firmware frame table and the emotion table, which this change does not touch.


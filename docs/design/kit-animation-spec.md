# Kit face animation spec, version 2

The plan (tiers, storage, what animates) is in [kit-animation.md](kit-animation.md). This page fixes the numbers, so the firmware kit face and the playground simulator implement the same thing. Each row says whether it is live on the robot today, live in the playground model, or planned. Version 1 moved the whole picture; version 2 animates the parts and keeps the whole-face sway as the base layer only.

## Why version 2

The owner's question: moving the entire face is not how a face feels alive. Animators and the robots people call lifelike (Cozmo and Vector eyes, desk-robot eyes in general) animate the features: each eye, brow and the mouth has its own position, size and lid cut, interpolated with springs, with the eyes glancing around on their own and blinks tied to where the eyes look. The whole head sways a little underneath. These are the principles used here: slow in and slow out (springs), anticipation, overlapping action (the head leads, the eyes follow, the brows and mouth trail), secondary action (breathing), squash and stretch, and timing that is not on a metronome.

## What the robot does today (firmware track, 2026-11-21)

| Part | Today on the kit face |
|---|---|
| Blink | First blink at 2500 ms, then a fixed gap of 5000 ms on every face (patch SF256, BLINK_FIXED_INTERVAL_MS; it replaces the random gap of patch SF238), closed 140 ms with one frame swap (no ramp), over neutral, thinking, speaking, listening, surprised, and sleepy for Sleepy and Tired. No double blink. |
| Speaking | One frame (mouth pose 6) while speaking. No loudness levels. |
| Rest | No idle timer. Sleepy shows only for the Sleepy, Tired, Closing and Sleeping emotions. |
| Emotion motion | Runtime shake and bounce of the whole picture (angry, shocked: shake; laughing, joy, excited: bounce). |

Everything else on this page is proposed (planned) unless the row says "live in the playground model".

## Layers

The composed face is drawn as separate layers, each a sprite cut from the pack shapes, so each can move on its own:

| Layer | Parts it carries |
|---|---|
| background (static) | screen color, the floor band, and everything that does not move on the robot: top, hat, ears, glasses frame, cheeks, nose, baked into one still picture |
| eye L, eye R | the eye shape and its pupil, highlights and lid cut, each with its own x, y, width scale, height scale, tilt and lid |
| brow L, brow R | the brow shape, each with y, tilt and arch |
| mouth | the mouth shape (levels 0 to 4 are poses; squash and stretch on top) |
| props | marks that belong to the face (tears, sparkles, quiet bars): shift with the parts |

The head is not a moving bitmap (firmware cost: a full-frame sprite moved at 8 Hz costs about 45 percent of a core). The still background holds the head features; only the small part sprites move.

Each part has a target (x, y, sx, sy, tilt, lid) and a spring-damper that chases it: `a = k (target - x) - c v`, with `c = 2 zeta sqrt(k)`.

| Part | k (1/s squared) | zeta | Feel |
|---|---|---|---|
| common sway offset (all parts together) | 40 | 0.90 | slow, heavy |
| eyes | 450 | 0.65 | the gaze spring: 90 percent of a jump in about 105 ms, settled in about 300 ms, so a gaze move spans 3 or more drawn frames at the 72 ms refresh the unit measures (SF269; 2600 and 45 ms before) |
| brows | 450 | 0.62 | the pose spring: about 8 percent overshoot, settles in about 300 ms (SF271; 900 and 210 ms before) |
| mouth | 2600 | 0.65 | the same spring as the gaze (SF238) |

Overlapping action: from patch SF238 the lag delays are 0 (the Big eyes face moved every part at once), so the eyes, brows and mouth follow the target together. Squash and stretch: the blink widens the eye by 0.0619 of the lost height (6 percent at a full blink, as the Big eyes face did), clamped to 0.85 to 1.15.

## Motion setting

Off, Low (half of every amplitude, same timing) and Normal. Off draws the still pose. Reduced motion in the browser selects Off.

## Base layer: sway of the parts (planned; live in the playground model as a whole-picture shift)

| Part | Number |
|---|---|
| Drift | Eased noise, 4 px across and 3 px up and down, changing over 10 to 15 s |
| Breathing | 15 breaths a minute (4000 ms), 1.4 px up and down (under 1.5 px, SF238), applied to all parts together; the brows take an extra 1 px (secondary action) |
| Clamp | 9 px across and 8 px up and down, never more than 3 px in 100 ms |

The sway and breathing are one common small offset added to the part layers (eyes, brows, mouth, props). The still background does not move, so at 4 px the face reads as alive without the head visibly sliding.

## Eyes (planned)

- Gaze drift (SF238, the Big eyes drift): both eyes share one target, a new one every 700 to 2200 ms, within 5 px in x and 3.5 px in y times the state's drift scale (neutral 1, sleepy 0.5, tired 0.4, excited 1.5, love 0, sleeping 0); the drift follows with an exponential of 260 ms and stops while the lid is at 40 percent or less. There is no tremor and no hold.
- Large gaze shift: every 6 to 10 s a shift of 6 to 10 px (a look to the side). The head leads by 75 ms, the eyes follow. With a 40 percent chance a blink is synced to the shift.
- Blink (SF238, the Big eyes blink; SF269 lengthened it): 110 ms down (linear in the blink factor), no hold, 140 ms up with (1 - t)^2, 250 ms in all so it spans 3 drawn frames at the 72 ms refresh (55 and 85 ms before: one drawn frame down), eye height scale 1 to 0.03 to 1, the width times (1 + 0.06 of the blink factor). The first blink is at 2500 ms, then a fixed gap of 5000 ms (patch SF256, the same interval on every face); the whole-frame blink is 140 ms. No double blink; the sleepy nod loop replaces blinking.
- Anticipation: before a large shift the eye height scale dips to 0.96 for 60 ms.
- Squash and stretch on emotion changes: a surprised eye grows to 1.12 with a 1.06 overshoot over 120 ms.

## Brows (planned)

Each brow is a separate target. A brow leads on surprise (it rises 80 ms before the eye widens) and trails on relax (it falls 110 ms after the eye). On thinking the left brow rises 5 px and the right drops 2 px. Brows follow the eye's lid cut: a half-closed eye lowers its brow 2 px.

## Mouth (planned)

Five speaking levels, chosen from the RMS of the last 80 ms of the audio that is playing now:

| Level | Mouth pose | Meaning |
|---|---|---|
| 0 | the character's neutral mouth | closed |
| 1 | 12 | small |
| 2 | 6 | medium |
| 3 | 13 | wide |
| 4 | 14 | round "O" (the tongue shows where the character has one) |

- Edges (RMS as a fraction of full scale): 0.02, 0.06, 0.12, 0.20.
- Attack 50 ms, release 100 ms, hold at least 80 ms per level; the mouth layer chases the level with its spring and squashes 6 percent taller at each level step up (settles in 120 ms), so the mouth breathes with the voice instead of ticking. Patch SF238 takes a cheaper road for the Big eyes face (a REBUILD of this part): the voice level (0 to 100) maps to an open amount, nothing under level 8, else 8 + (1 - (1 - x)^2) * 82 percent with x = (level - 8) / 92; the open amount follows with an exponential of 40 ms opening and 105 ms closing; one open mouth sprite (pose 6) is scaled from 0.45 to 1.2 tall and 0.85 to 1.1 wide by it; below 6 percent the frame's own mouth shows. With no fresh level while speaking the open amount flips every 180 ms between 40 to 80 percent and 0 to 20 percent.
- Crossfade between adjacent levels over 60 ms in opacity steps 0.25, 0.5, 0.9, 1.0.
- After the audio ends the mouth closes after 300 ms.
- Characters with no mouth (Glow, Eyes only) carry speech in the eyes or halo with the same levels.

## Targets per state (planned; "live" marks the playground model)

| State | Head | Eyes | Brows | Mouth |
|---|---|---|---|---|
| idle | sway | wander, blink | rest | neutral |
| listening | lean (-2, +3), settle 300 ms | scale 1.10, gaze to the front, fewer saccades (every 3 to 6 s) | both up 4 px | small attentive (level 1 shape), tilts 2 degrees |
| thinking | up and left (-5, -4) over 600 ms | gaze up-left, slow saccades toward the same corner | left up 5 px, right down 2 px | corner shifted 12 px right |
| speaking | bob 2 px at levels 3 and 4, 1 px at level 2 | wander slows, blink on phrase ends | rise 1 px on stressed levels | levels 0 to 4 as above |
| sleepy | droop +6 px over 3 s | lid cut to 40 percent, slow blinks (close 160, open 220 ms) | down 3 px | small, flat |
| surprised | back 2 px | scale 1.12 then 1.06 | up 6 px, 80 ms before the eyes | round |
| emotions with runtime motion | shake or bounce on top of the sway | per emotion pose | per emotion pose | per emotion pose |

## Limits and cost (firmware track, measured on the unit)

- A full 320 by 240 redraw is about 56 ms and a 100 by 70 box about 5 ms; moving a part touches its old and new bounds only.
- Update rate: 33 ms per part tick (30 Hz) only while a part moves; an idle face costs nothing. Budget: at most 3 part moves per tick (about 15 ms at the 30 Hz peak, 10 to 15 percent of a core during motion).
- Sprites carry alpha (RGB565A8, 3 bytes a pixel): an eye box up to 96 by 96 is 27.6 KB per pose, a mouth box up to 100 by 60 is 18 KB, a brow box 80 by 30 is 7.2 KB. The composer emits sprites only for the poses a character's emotions use (the emotion table lists them); rarely used ones are RLE compressed and decoded on demand into a 2-slot cache per part. Estimate: 1.2 to 1.6 MB of PSRAM at most.
- Blink is a vertical scale of the eye sprite (pivot at the eye center): one box redraw. Tilt is allowed up to 12 degrees per eye, on the two eyes only, at most 10 Hz (a rotation of a small box costs about 8 to 10 ms).
- The playground has no such limits; it shows the target quality and uses the same numbers.

## Audit design verdicts (speaking mouth, one line per face)

- Atlas, Bruno, Clover, Daisy, Big eyes, Hose: FIXED (five growing levels from a closed mouth).
- Cosmo, Ember, Robo: FIXED. Level 0 is now a closed smile or a thin bar; the open grin and the teeth row show only in the happy frame. Robo's mouth color is lighter so the levels read on the chrome screen.
- Stock, Simple: FIXED. The line grows into filled ovals, thicker at each level.
- Glow: FIXED (halo pulse). Eyes only: FIXED. Speech is a lift of two arcs above the eyes, one step per level (no mouth).
- Iris: FIXED. The pal mouth opens through an oval with a tongue, the round level is the widest. Pixelbot: FIXED. The pixel mouth grows from two cells to a 7 by 4 block.
- Listening, muted and quiet on the faces without brows: FIXED with pose art. The flat mouth pose is the muted zipper bar on every calm mouth kind (the frame table is unchanged), the dot and pixel eyes grow much more in the wide pose, the ring eyes get a lid in the sleepy pose, and the quiet bars are a larger pause icon.
- Audit state: every face has no flag other than the emotion pair notes (laughing and joy, sad and crying, surprised and shocked, and the other listed pairs), which stay notes.

## Machine-readable numbers

The numeric tables are in `docs/design/kit-animation-spec.json`. The firmware header `maipai_kit_anim_const.h` is generated from that file and a drift test compares them; the playground reads the same file. When a number changes, change the JSON first and the tables here to match.

## Where each side implements it

- Playground model (core level, same numbers): `scripts/virtual-unit/face_anim.js` (levels, blink), `scripts/virtual-unit/face_motion.js` (whole-face sway, version 1) and the layered renderer that replaces the whole-picture shift (version 2, planned work). It draws on the pictures the firmware parts core makes, one layer per part, so it models the firmware and does not replace it.
- Firmware: the firmware track owns the constants header and the series that carries these numbers. When it lands, the playground reads the same values and a drift test compares the two.
- Removed from the playground because the robot does not do it: the double blink and the 60 s rest timer.

## Big eyes motion (patch SF238)

The Big eyes motion numbers, in `kit-animation-spec.json` (sections `drift`, `blink`, `pose_spring`, `lids`, `love`, `mouth`):

- Pose spring: a new frame kicks a spring (k 450, zeta 0.62) that squashes the eyes 10 percent tall and 4 percent wide, the mouth 12 and 5 percent, and lifts the brows 2 px, then rings back with about 8 percent overshoot and settles in about 300 ms.
- Lids (the eye height of the eye sprite, anchored on its bottom edge): tired 55 percent; sleepy 45 percent with a six step nod loop (stare at 67 for 900 to 1900 ms, droop to 15.5 over 1000 to 1500 ms, shut 300 to 800 ms, snap to 95 in 140 ms, settle to 67 over 500 to 1200 ms, a half droop of 700 to 1000 ms; the first stare lasts 3200 ms); closing lowers the lid over 1500 ms (smoothstep) to 12.5 percent; waking goes shut to 50 in 220 ms, to the base in 260 ms, then one stretch blink of 260 ms dipping to 20.5 percent (its peak at 45 percent of the time). A lid eases with an exponential of 28 ms closing and 85 ms opening.
- Tired yawn: every 6000 ms, from 10 to 60 percent of the cycle, the mouth grows to 1.8 tall and 0.73 wide with sin^2.
- Love: the heart eyes scale by 1 + 0.14 sin^3(2 pi 1.2 t).
- Frames: each layer keeps up to 12 sprites, each cropped to its own tight window; the build adds frames in this order while the 400 KB budget holds: neutral, blink, speaking, sleepy, thinking, happy, listening, surprised, loving, tired, sleeping (and the open mouth sprite). A frame that does not fit, or whose layers differ from the whole frame, shows as the whole-frame image.
- Not done (marked in the lane result): the pupil that moves more than the eye (the art has no pupil in the eye sprite), the thinking dots wave, the snore puff and drool, the color ease between emotions, the wink as a motion, the smile that flattens before the mouth opens, and the closed-eye arcs of the closing lid (the squash shows a thin eye).

## Big eyes live motion numbers (patch SF245)

The Big eyes kit face is drawn live (shapes at their final size every refresh), so the motion core hands back numbers, never sprite scales. This is the motion model of the earlier Big eyes drawing, rebuilt in `maipai_kitmotion_core.h` with its numbers in `kit-animation-spec.json` (sections `pose_spring`, `gaze`, `drift`, `blink`, `lids`, `mouth`, `tint`, `dots`, `snore`, `update`). The firmware call is `mkm_step_live`; the old `mkm_step` is the same step without the live output.

- Pose spring: `sw sh dy lid slant cheek rscale rlift gx gy`, the brow group (`brow blift btilt br`), `heart` and `mon` ease to the emotion's targets with k 450 and zeta 0.62: about 8 percent overshoot, settled in about 300 ms. `lid`, `cheek`, `brow`, `heart` and `mon` are held in 0 to 1. Every spring in the core is solved exactly (not sub-stepped), so the curve is the same at a 1 ms step, the 20 ms display refresh and the cap. Sub-stepping at 8 ms gave 8.0 percent overshoot at 1 ms but 6.0 at 20 ms for the pose and 6.3 against 3.1 for the gaze, which is why the sub-step number was dropped.
- The whole-frame pose kick of SF229 is off for this kit (`mkm_set_kick(s, 0)`); a change of face moves by the pose spring alone.
- Gaze: the host's gaze (-100 to 100, 10 px at the edge), the idle jitter and the drift go through the gaze spring (k 450, zeta 0.65). Idle jitter, only while idle: every 2000 to 6000 ms, 70 percent of the time a new place within 2 px across and 1.5 px up and down, 20 percent back to the middle, 10 percent nothing. The mouth follows the gaze at 0.8 across and 0.2 up and down. The total eye center offset the drawer uses is the gaze output plus the pose `gx gy`; the pupil's extra travel is the drawer's.
- Drift: both eyes share one target every 700 to 2200 ms, 5 px across and 3.5 px up and down (5 and 0.7 of 5) times the state's scale, exponential 260 ms, off while the lid is at 40 percent or less.
- Lid, in percent open: the target is the emotion's own lid (capped, for example 82 while thinking; less 12 at low battery), the closing smoothstep to 12.5 over 1500 ms, the waking legs (smoothstep to 50 in 220 ms and to the base in 260 ms, then the stretch blink dipping to 20.5 with its peak at 45 percent) or the nod loop; the lid follows it with an exponential, 28 ms closing and 85 ms opening, snapping when within 0.4 percent and the target is still. The loop is six steps run 1 2 3 4 5 0 and starts at the droop: stare at the held lid (base + 22) for 900 to 1900 ms, droop to 15.5 over 1000 to 1500 ms, shut 300 to 800 ms, snap to 95 for 140 ms, settle to the held lid over 500 to 1200 ms, a half droop of 700 to 1000 ms that returns to the held lid. A lowered lid (camera off) goes to 0 with no blink and no drift. The closed arcs fade in as `closed = clamp((26 - lid) / 12)`.
- Blink: the factor b of `blink` (110 ms linear, 140 ms with (1-t)^2), scheduled in the core for every awake state: first at 2500 ms after the face starts, then 2600 + rand mod 2600 ms after a blink ends; never while sleepy, shut or lowered. A wink holds the right eye's factor at 1 for 900 ms.
- Mouth stroke (`w bend t wob split tilt`): the emotion's resting stroke; the voice's open amount (nothing under level 8, else 8 + (1-(1-x)^2) * 82 percent) turns it into the pill (thickness to 28.087, chord to 9.913) while the curve flattens first by (1 - min(1, 2.2 open)); the tired yawn adds 18 to the thickness and takes 4 off the chord with sin^2 from 10 to 60 percent of every 6000 ms; the snore opens it to 30 percent. The stroke eases with tau 40 ms while the voice or the snore opens it, 105 ms closing after speech and 90 ms for a mood change; the thickness uses 0.8 of those.
- Tint: the state's face color eases with tau 220 ms. A first live step, or `mkm_live_snap`, lands every number on its target at once.
- Thinking dots: three dots, a 1200 ms wave, dot i 400 ms behind the one before (offsets (3 - i) x 400 ms), alpha 89 to 255, 8 px of rise, diameter 13 and spacing 26.
- Heart: size factor 1 + 0.14 sin^3(2 pi 1.2 t). Snore: mouth weight cycle of 3400 ms (in 1100 to 30 percent, hold 300, out 1300, rest 700), the puff (d 10, from 34 across and 6 up of the mouth center, rising 10 across and 16 up while it fades from 200) on the way out, and the drool (d 6, 30 left and 10 down, sliding 16 px over 1600 ms while it fades from 220 to 70) first at 4000 ms, then every 6000 to 14999 ms after the last one ends.
- Motion setting: off lands every number on its target (still pose, no blink, no drift, no voice, no wave); low halves the drift and the idle jitter, not the host's gaze.
- Stepping contract: one `mkm_step_live` per display refresh (the LVGL period, 20 ms) with the real elapsed ms. The schedulers (lid phases, blink, drift, idle jitter, snore) run on the true clock; the springs count a step as at most 50 ms (`pose_spring.dt_cap_ms`), so a stalled frame never throws a part; the exponentials are exact for any step. `mkm_busy` says when nothing moves, and a still face needs no redraw.

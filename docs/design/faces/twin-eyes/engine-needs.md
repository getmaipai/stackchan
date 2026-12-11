# Twin Eyes: what the engine must support

The animations are data (parts, presets, a state binding). Today they cannot be stored or played as data. This page is the exact gap, mapped to the 8-step route in [95-face-parts-vs-stock.md](../../foundation/95-face-parts-vs-stock.md), so the engine is built once for every face.

## The gap, from the code

- The good animated eyes are code for one recipe (eyes part 17 with mouth part 13). Parts are lists of still poses; no part carries motion (`scripts/face-kit-pack.py:105`).
- Live path (Big eyes): one spring on 16 pose numbers (`MKM_PS_SW`, `SH`, `DY`, `LID`, `SLANT`, `CHEEK`, `RSCALE`, `RLIFT`, `GX`, `GY`, `BROW`, `BLIFT`, `BTILT`, `BR`, `HEART`, `MON`), a lid state machine (awake, tired, sleepy, shut, lowered), a blink scheduler, drift, breathing, wake, wink, a heart beat, tint, a stroke mouth. The emotion to pose table is C code (`maipai_bigeye_core.h:132`).
- Sprite path (every other recipe): five parts (two eyes, two brows, mouth) get a position and a scale per part from one shared set of springs. No lid angle, no lower lid, no glint, no tint, no gaze (answers `applied` false).
- Named faces (wink, silly, excited, ...) are rows of flags in a code table (`maipai_bigeye_core.h:785`).
- Checked against: patches SF229, SF238, SF245 and the generated page [face-and-animation](../../foundation/how-it-works/face-and-animation.md). The replayed firmware tree was not rebuilt for this note.

## Required pieces

| # | Piece | What it does | Exists today? |
|---|---|---|---|
| E1 | Live part table | Pack records for the live part kinds (eye, lid, inner effect, outer effect, brow, cheek, mouth) with parameters; the firmware asks "is this part live" per shelf | No (the check is "is this the Big eyes recipe") |
| E2 | Preset player | One cursor per part kind; sparse keyframes (t, ease, channel values); loop, once, hold; the five easings; per-eye `L` and `R` values | No. Springs and fixed code only |
| E3 | State binding table | State word (idle, happy, listening, ...) to preset names per part kind, with a blend-in time | No. It is `maipai_bigeye_core.h:132` and `:785` as C |
| E4 | Blender | Starts each preset from the values on screen; eases outgoing to incoming over the blend time; layers `blink` and `wink` on top | Partly: the pose spring retargets without snapping (k 900, zeta 0.62) |
| E5 | Overlays as parameters | `drift`, `breathe`, `blink`, `voice` with their numbers in data | Yes as code (`drift_*`, `blink_auto`, breathing, voice `open`); numbers are constants |
| E6 | Channel to drawer map | The drawer reads channels, not Big eyes pose numbers. Adds: lower lid `lo`, inner effect swap and size, outer effects (`ek es ea`), brow arch `ba`, mouth roundness and width `mr mw`, per-eye gaze, lid and brow, lead-eye lag | `sx sy gx gy la ck bl bt c mb mo` have a counterpart; `lo gl js jx jy ek es ea ba mr mw` and per-eye split do not |
| E7 | Shape and memory check | Count shapes per face against the caps (24 eye, 24 mouth, 8 props); refuse over budget | No (route step 6) |

## Map to the 8-step route

| Route step | What Twin Eyes needs from it |
|---|---|
| 1 Prove the sprite path | Not required (Twin Eyes is live shapes), but run it first: it shows whether the shared motion works on the glass |
| 2 Name the live parts | E1. Give `eye.pebble`, the lids, the effect parts, `brow.arc`, `cheek.blush`, `mouth.curve` part ids and a live mark |
| 3 Mix live and sprite layers | Lets Bramble use live eyes with the ribbon mouth and Twin Eyes use live eyes with no mouth |
| 4 Move the looks out of code | E2, E3, E5: the preset tables and the state binding go into the pack |
| 5 A second live eye set | E6. Twin Eyes is the second set; the test is Big eyes and Twin Eyes both on the one drawer |
| 6 Shape and memory check | E7 |
| 7 Face builder page | Lists the parts and presets as shelves; the preview page of this folder is the first prototype of the preview |
| 8 Share and keep | A recipe is 13 ids and 17 colors, so a saved Twin Eyes or Bramble is the existing format. Presets travel with the parts, not the recipe |

Build E1, E2, E3 and E6 once; every card and every future face then needs data only.

## Order for the implementing helper

1. Pack format: a live part table and a preset table (sparse keys), with a host packer test that round-trips `twin-eyes.json`.
2. Host reference player (Python) that reproduces the preview timelines, with golden samples every 50 ms; the firmware core is ported from it, with a C test on the same goldens.
3. Drawer reads channels; the Big eyes face is first re-expressed as presets and must match the measured live path before Twin Eyes is added.
4. Add the state binding table and the Twin Eyes recipe to `face_kit_recipes.json`.

## Which cards run on existing code

| Card | Support today |
|---|---|
| [Idle](idle.md) | Already supported by existing code (for Big eyes only) |
| [Idle, tall bars](idle_tall.md) | New: no existing code does this |
| [Idle, wide](idle_wide.md) | New: no existing code does this |
| [Blink](blink.md) | Already supported by existing code (for Big eyes only) |
| [Double blink](blink_double.md) | New: no existing code does this |
| [Look left](look_left.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Look right](look_right.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Look up](look_up.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Look down](look_down.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Look around](look_around.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Side look](side_look.md) | New: no existing code does this |
| [Happy arcs](happy.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Laugh](laugh.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Love (heart eyes)](love.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Star-struck](starstruck.md) | New: no existing code does this |
| [Wink](wink.md) | Already supported by existing code (for Big eyes only) |
| [Proud](proud.md) | New: no existing code does this |
| [Shy](shy.md) | New: no existing code does this |
| [Excited (dance face)](excited.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Thinking (question mark)](thinking.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Confused](confused.md) | New: no existing code does this |
| [Surprised](surprised.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Scared](scared.md) | New: no existing code does this |
| [Angry](angry.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Grumpy](grumpy.md) | New: no existing code does this |
| [Sad](sad.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Crying (tear)](crying.md) | New: no existing code does this |
| [Sick](sick.md) | New: no existing code does this |
| [Low battery](low_battery.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Sleepy (zz marks)](sleepy.md) | Already supported by existing code (for Big eyes only) |
| [Sleeping (floating z)](sleeping.md) | Already supported by existing code (for Big eyes only) |
| [Snooze (bubble)](snooze.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Yawn](yawn.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Wake](wake.md) | Already supported by existing code (for Big eyes only) |
| [Listening](listening.md) | New: no existing code does this |
| [Speaking](speaking.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Quiet (muted or camera off)](quiet.md) | Already supported by existing code (for Big eyes only) |
| [Bored (flat lines)](bored.md) | New: no existing code does this |
| [Dance groove](groove.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Silly (dance face)](silly.md) | Partly supported by existing code (for Big eyes only); the rest is new |
| [Dizzy (spirals)](dizzy.md) | New: no existing code does this |
| [X eyes](x_eyes.md) | New: no existing code does this |

"Existing" always means the Big eyes live path for Big eyes. Not one card runs as Twin Eyes data until E1 to E3 exist. The kit motion cores (`maipai_kitmotion_core.h`) give the sprite path drift, blink squash, sleepy nod, yawn, heart beat and a voice-scaled mouth for the five sprite parts only; they cannot draw a lid angle, a lower lid, a glint or a tint.

# Kit face animation, firmware side of version 2 (design note)

This page says how the unit will implement [kit-animation-spec.md](kit-animation-spec.md) (the numbers, in `kit-animation-spec.json`). Nothing here is built. It is written so a Codex lane can start from it.

## What the unit has today

One module draws the face: `maipai_kitface.cc`. It holds up to 39 whole-face frames (RLE16, about 6 KB each, in PSRAM), shows one in a single LVGL image, and swaps the frame on emotion, speech, listening, privacy and blinks. A frame swap redraws the whole 320 by 240 picture (about 56 ms). That is why blink is a frame swap and why moving the whole face is not affordable.

## The layer model

Seven LVGL image objects over a static background image, all created once at boot, none created or deleted while the face runs (the internal heap block is the tight resource):

| Object | Content | Moves |
|---|---|---|
| `bg` | the character with eyes, brows, mouth and face props removed (head, top, hat, ears, glasses frame, cheeks, nose, floor band) | never |
| `eye_l`, `eye_r` | one eye sprite each | x, y, scale (blink and squash), tilt up to 12 degrees |
| `brow_l`, `brow_r` | one brow sprite each | y, tilt |
| `mouth` | one mouth sprite | y, scale |
| `props` | tears, sparkles, bars | follows the part offset |

Sprites are RGB565 with alpha (3 bytes per pixel), cut to the shape's own box: eye up to 96 by 96, mouth 100 by 60, brow 80 by 30 (the spec's `sprites` block). A sprite is decoded from RLE into one of two cache slots per part; the part only needs the sprites its emotion table rows name (eyes 8 poses, brows 6, mouth 6 plus the five levels).

## The composer

`mpp_compose` already draws a recipe's shelves for a pose row. SF228 adds `mpp_compose_part(shelf, pose, box, canvas_rgba)`: the same shape renderer into a transparent canvas, one shelf at a time, plus a bounding box. The static background is the existing neutral frame composed with the eyes, brows, mouth and props shelves left out. The full-frame RLE frames stay as the fallback and the first frame (SF208 and SF213): the face shows the old whole-frame image until the layers are ready, then the layers take over without a visible change (same pixels at rest).

## The frame-table hooks

`mk_frame_poses(frame)` already says which pose each shelf shows for each of the 39 frames. The layer engine reads the same row: a frame becomes a set of targets (eye pose, brow pose, mouth pose, prop pose) instead of one picture. Emotions, speaking, listening, thinking, privacy and error keep choosing a frame number exactly as `mkf_choose` does today; only what is drawn for that number changes.

## The tick

A 33 ms timer runs only while a part moves. Each tick advances each part's spring toward its target (constants from the spec JSON, generated into `maipai_kit_anim_const.h` with a drift test, like the emotion table), applies at most three part moves, and writes `lv_obj_set_pos`, scale and rotation on the image objects. The mouth level comes from the playback loudness (RMS of the last 80 ms, five levels); the audio tap is a separate small patch. The motion setting (off, low, normal) scales every amplitude; off holds the still pose.

## Cost to measure before anyone depends on it

| Item | Estimate | How to check |
|---|---|---|
| PSRAM for sprites | 1.2 to 1.6 MB | free PSRAM after compose (now 6.6 MB) |
| Compose time | +10 to 20 s over 17 to 35 s today | `total_ms` in `self.character.status` |
| Internal RAM | about 1.5 KB for seven objects | `internal_big` (now 31,744 B) |
| CPU while moving | 10 to 15 percent | tick time log; dirty area per tick |

## Order of work (about 30 hours)

1. SF228: part composer and the seven-object layer view with the static background; parts at rest equal the full frame (a pixel test against the simulator).
2. SF229: springs, saccades, blink synced to gaze shifts, motion setting.
   SF238 (Big eyes motion): the gaze drift replaces the saccades, the old blink curve and gap, the pose spring, the lids, the yawn, the love beat and the speaking mouth from the voice level; up to 12 sprites per layer, each in its own tight window, so more frames show as layers (see kit-animation-spec.md, "Big eyes motion").
3. SF230: emotion targets, brow lead and trail, mouth levels from loudness.
4. SF231: constants header from the JSON, host tests, the real-kit simulator commands for layers.
Each step goes out by over-the-air update with the read-back (crash info, `internal_big`, `psram_free`, a capture).

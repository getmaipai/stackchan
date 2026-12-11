# Glass fidelity: the face on the robot is the face that was approved

Status: slice 1 built (patches SF255a and SF255b) as variants 2 and 3, waiting for its first flash and capture. The default stays the restored Big eyes (variant 1, SF254, the owner's stopgap) until every state of the sprite face passes on glass; the flip is then one line. Owner problem, 2026-11-26: the real screen looked nothing like the Face Design Board. From now on the unit shows only pictures that were rendered offline from the Board's own numbers, and a script compares a real-glass capture with them.

## Why build 12536 looked wrong

The "before" pictures are the 12536 devcaptures in [on-glass/](../../images/on-glass/) ([compare.png](../../images/on-glass/compare.png): Board left, glass right). The unit drew the face from LVGL primitives and polylines (`maipai_twineyes_core.h`, patches SF249 to SF252), and the virtual renderer every helper used to check it did not draw what the unit draws. Line numbers are in the replayed tree.

- **Neutral:** two tall 80 by 138 pills (`TWE_EW`, `TWE_EH`, `TWE_RADIUS_PCT`, lines 25 to 30). The Board's Eyes only eyes are 84 by 88 near-square blocks; the owner says the face should be "just 2 balls for eyes".
- **Happy:** the arch is `twe_arc`, a quadratic stroked as six straight segments (lines 502 to 513), 14 px wide (SF252). Six segments on an 80 px arch show as facets, and the blush pill under it makes each eye read as a cap. The Board cuts the eye with an ellipse instead (the `cheek` cut).
- **Sleepy:** a flat lid cut at 45 percent of a tall box with a large corner radius (`twe_spec` TWE_SLEEPY, line 139). What is left is a bowl. The Board cuts 55 percent of a short box with a slight slant.
- **Speaking, listening, idle, muted, camera off, dance:** all showed happy arches because the emotion the unit held was in the happy family. `twe_state_of` (lines 805 to 829) let speaking and listening win only over neutral, and mapped content to happy. The kit pose rows for speaking, listening, muted and camera off keep the emotion (`MBE_NAMES`, `maipai_bigeye_core.h` lines 785 to 789), so forcing those frames changed nothing.
- **Sad, angry, doubt, love, dizzy, sleeping could not be captured:** `self.character.pose` takes only the 12 kit frame names, and `self.face.bench_emotion` exists only in the bench build (`CONFIG_MAIPAI_FACE_BENCH`).

## The approach: pre-rendered sprites, the unit only places them

1. **One parameter file.** [board-face.json](board-face.json) holds the Board's numbers (its `BASE` and `SPEC` tables, the eye, lid, cheek and decor drawing) for two styles: round eyes (the Board's Flat big eyes skin with the mouth off: two round balls, a black pupil and two glints) and Eyes only (84 by 88 blocks).
2. **One exporter.** `scripts/export-face-sprites.py` ports the Board's drawing code and renders every state at 4 by 4 supersampling, so edges are anti-aliased. The face is one color on black, so each sprite is an alpha mask. It writes the masks as RLE into `firmware/patches/SF255a-board-face-sprite-data.patch` and the reference pictures into [face-sprites/](../../images/face-sprites/).
3. **A thin player on the unit.** `maipai_facesprite_core.h` (SF255b) picks a mask for the left eye, the right eye and the decor. It decodes the one a layer needs into that layer's PSRAM image when the picture changes, and moves it by whole pixels for gaze drift, breathing and the host gaze. A blink swaps in three squashed-pill frames. A state change happens behind a blink. The unit never draws a shape.
4. **A pixel gate.** `scripts/glass-diff.py CAPTURE.png --style round_eyes --state sad` compares a devcapture with the exporter's composite. It skips the status row, searches a small shift and passes at 1.5 percent or fewer differing pixels. The Board's own pictures pass against the export. The 12536 glass fails at 5 to 19 percent (`host/tests/test_facesprite_core.py`).

## Cost on this unit

| Item | Before (main with SF254) | After (SF255a, SF255b) |
|---|---|---|
| App image (devcapture) | 3,868,160 B, 267 KB left under the update limit | 3,948,624 B (+80,464), 188 KB left (floor 64 KB); nofont about 206 KB left |
| Sprite data in flash | none | 73,322 B: 2 styles, 17 states, 3 blink levels, 100 sprites, 64 masks |
| Internal RAM, static | dram0 data 30,004 B, bss 49,704 B | +0 B data, +32 B bss (the player's flags) |
| Internal RAM, at run time | none for the face | none: the player and three images live in PSRAM |
| PSRAM | 6 KB of shape lists | 147 KB: one image per layer, sized for its largest sprite (42.6, 42.6 and 62.2 KB) |
| Draw time | full redraw 26 to 35 ms, shape rasterizing every change | image blend of 3 sprites; a change decodes one mask of at most 20,736 pixels (not yet timed on the unit) |

The largest internal block (30,720 B on 12535) is not touched by the player: every allocation is `MALLOC_CAP_SPIRAM`. The flash helper reads it after the flash.

## What stays, what goes

- **Reused:** the layer objects and their RGB565A8 descriptors (SF228b, SF246), the live recipe switch, the speech and gaze inputs, the status JSON.
- **Kept:** variant 1, the restored Big eyes (SF253), is the default until the sprite face passes on glass; variant 0, the tall eyes, stays selectable.
- **To throw away after the owner approves the sprites on glass:** the tall eyes' shape code and its virtual renders (`twe_eye_shapes`, `twe_prop_shapes`, `docs/images/tall-eyes/`), the polyline arch, and every offline renderer that claims to show the unit without a glass check.
- **Not used for this:** the mpk2 kit pack. It stores vector parts, which the unit would still have to rasterize. Sprites are finished pixels.

## Slices

1. **Done (SF255a, SF255b):** both styles, every Board state (neutral, happy, sad, angry, doubt, sleepy, speaking, thinking, listening, surprised, love, dizzy, sleeping, low battery, offline, muted, quiet), the blink frames, still mode, every state settable, the mapping fixes.
2. **Next:** animated decor (sparkles, tears, z, dots, hearts as 6 to 8 frame loops), the speaking pulse frames, and the Board's spring between states as 2 or 3 in-between frames.
3. **Then:** the Board page exports `board-face.json` itself, so a design change on the page is one export away from the unit.

## Verification rule

No face change is done until a real-glass capture of each changed state passes `scripts/glass-diff.py` and someone has opened the capture and the reference side by side. A virtual render is not evidence of what the glass shows.

Capture recipe (devcapture build): `self.face.set {"variant":2,"still":1}`, then for each state `self.character.pose {"name":"<state>","hold_ms":8000}` and a capture, then `self.face.set {"still":0}`. Repeat with `variant` 3 for Eyes only.

# Face kit layers: memory and cost

Status: drawn and counted on the host. Nothing here has run on a unit. Numbers marked estimate must be measured with the unit's compiler and panel before anything lands.

## Why layers

A face is a stack of separate drawn layers, not a stored picture. Nine heads and 24 accessory parts drawn as whole pictures would be 9 times 24, or 216 pictures for each of five states. At 320 by 240 in RGB565 (153,600 bytes each) that is about 33 MB per state, 166 MB for five. Drawn as layers, the same variety is nine head paths and 24 accessory shapes: about 1.2 KB of accessory shape data (estimate) plus a few hundred bytes per head. N heads plus M accessories, never N times M. Nothing is stored per face except the record below.

## Layer order

Back to front: backdrop, head silhouette, ears, headphone band, top piece, cheeks, eyes, glasses, brows, nose, facial hair, mouth, hat, neck piece, headphone cups. That is two fills plus at most 13 part layers; a face with the most common accessories draws about 10. The face parts are scaled to 92 percent inside a head so no part leaves the shape.

## The live face and the drift (patches SF258 and SF261)

A live face (Big eyes, tall eyes, picture faces) draws the background once and moves a few parts over it. The eyes, brows and mouth are drawn live. The hair, the cheeks and one front sprite (the recipe's glasses, nose and facial hair, drawn together at the neutral pose, over the eyes and under the brows and the mouth) are static sprites that drift with the head. A recipe with a hat, neck piece or headphones keeps all of these in the background, glasses included, so they stay still. The idle drift is one core for every face: a spring and a soft second stage move each part by its own share (eyes and brows all of it, the glasses, nose, facial hair, hair and cheeks 80 percent, the mouth 60 percent), with no wander on top, so a resting face never twitches by a pixel. `host/tests/firmware/kitlayer_core_test.c` proves the live layers equal the whole frame at rest for every fixture recipe.

## Anchor points

Every accessory is placed from a named anchor in face space (320 by 240), never from a head, so any accessory fits any head: `eye_l` (100, 112), `eye_r` (220, 112), `brow_l` (100, 58), `brow_r` (220, 58), `forehead` (160, 56), `nose` (160, 150), `mouth` (160, 180), `chin` (160, 214), `ear_l` (24, 128), `ear_r` (296, 128). The firmware keeps one table of ten points; a part is a short shape list relative to them. The sheet draws the anchors and shows one hat, glasses and scarf on all nine heads.

## Cost per accessory (estimate)

Counted by `accessory_cost()` in `scripts/face-kit-art.py`; the full table is on `docs/dev/face-kit-sheet.html`.

| What | Value |
|---|---|
| Accessory parts | 24 (5 hats, 5 facial hair, 4 ears, 3 neck, 2 headphones, 5 glasses) |
| Primitives per part | 1 to 7, stubble is 34 small dots |
| Shape data per part | 12 to 84 bytes (12 per primitive); stubble 408; all 24 together 1,248 |
| Draw cost | the covered box times 0.733 ms per 1,000 pixels: 0.6 to 21 ms for most parts, 31 ms for over-ear headphones (an upper bound, since it uses the box, not the shape) |
| RAM | none: shapes are const flash; the record is the only state |
| LVGL objects | 0 added if drawn in the one existing draw callback |

A face with a hat, glasses and a scarf is about 20 ms of accessory drawing at the upper bound.

## Risk to measure

The entry frame rule is 100 ms one-off. A first draw of a headed face fills the backdrop (76,800 pixels, about 56 ms at the bench constant) and then the head (up to about 50,000 pixels, about 35 ms) before any part, which already approaches 100 ms. Options: draw only the head's own area over a screen background color set once; draw the head while the screen is faded; keep the silhouette fixed and redraw only the face area on a state change. Decide after one measurement on the unit with the real build.

## Record

13 shelves, 39 bits (eyes 3, brows 3, mouth 3, nose 3, top 4, glasses 3, cheeks 3, hat 3, facial 3, ears 3, neck 2, phones 2, head 4), packed in 5 bytes plus 1 byte for the palette id: 6 bytes. A custom palette is 17 colors in RGB565, 34 bytes. That packed form is the host's compact form; on the bot the recipe uses one byte per shelf so shelves can grow (`docs/design/character-recipe.md`). See `docs/design/character-shuffle.md` for the data shape.

## Not done

Texture and pattern fills for robot heads, hair accessories beyond the bow and headband, scars, and sad-set mouth families are not in the kit yet. They are new parts on existing shelves and need no format change.

# Rubber hose: Grumpy

Card `grumpy`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

A sideways glance under flat half lids, one brow lower, a small lopsided frown. A slow sulk, not an outburst.

- Trigger: held anger, a quiet scold, a long wait.
- Type: hold (loop of 5200 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (140 ms: 55 close, 85 open, 15 percent doubles).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `pupil.lens` | eyes | new | Large black pupil with our own highlight: a slanted lens-shaped cut-out up and left, plus one tiny dot. |
| `lid.upper` | eyes (sub-layer) | reuse | Upper lid cut, filled with the `shade` token and edged with a 5 px line. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `cheek.freckles` | cheeks | new | A kite of four brown dots under each outer eye. Replaces `cheek.blush` on this face. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `mouth.crease` | mouth | new | A small bracket beside each mouth corner. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `shade`, `freckle`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`lid` 0.38, `tilt` 8, `px` -0.7, `py` 0.2, `blR` -3, `bt` 10, `ba` 4, `bw` 8, `mw` 50, `mu` -6, `ml` -6, `cl` -3, `sk` 5, `wrk` 1.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | sway | pose above |
| 2600 | sway | `px` -0.5, `py` 0.25 |
| 5200 | sway | `px` -0.7, `py` 0.2 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 27.4 to 33.4 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 lid wedges, 2 mouth creases, 2 freckle sets).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `lid.upper`, `brow.leaf`, `mouth.curve`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`, `cheek.freckles`, `mouth.crease`.

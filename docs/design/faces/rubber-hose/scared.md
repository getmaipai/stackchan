# Rubber hose: Scared

Card `scared`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

Wide eyes with tiny pupils that dart, brows pinched up in the middle, a small wobbly mouth with chattering teeth, a sweat drop.

- Trigger: a sudden fall, a loud bang, the dark.
- Type: loop (loop of 1200 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (off in this state).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `pupil.lens` | eyes | new | Large black pupil with our own highlight: a slanted lens-shaped cut-out up and left, plus one tiny dot. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `mouth.teeth` | mouth (sprite layer) | new | A white strip with thin dividers along the top inside of the mouth. |
| `fxout.sweat` | props | reuse | One drop at the temple, sliding. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `mouth_in`, `drop`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`ew` 88, `eh` 108, `pr` 0.2, `px` 0.4, `py` -0.1, `bl` 10, `bt` -22, `ba` 6, `frk` 0, `mw` 56, `mu` 0, `ml` 30, `cl` -2, `mr` 0.1, `mt` 0.7, `wob` 1.5, `swt` 1, `shk` 1.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | pop | pose above |
| 300 | snap | `px` -0.4, `ml` 24 |
| 600 | snap | `px` 0.35, `ml` 32 |
| 900 | snap | `px` -0.35, `ml` 25 |
| 1200 | snap | `px` 0.4, `ml` 30 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 28.7 to 34.7 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: an open mouth fill, a teeth strip, 1 sweat drop, 2 freckle sets).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `brow.leaf`, `mouth.curve`, `fxout.sweat`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`, `mouth.teeth`.

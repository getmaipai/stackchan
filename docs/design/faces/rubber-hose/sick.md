# Rubber hose: Sick

Card `sick`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

A green tint, heavy lids, pupils drifting down, a small wobbly mouth, a sweat drop and a slow sway. Reads as unwell, not sad.

- Trigger: a fault, overheating, a bad update.
- Type: loop (loop of 2600 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (140 ms: 55 close, 85 open, 15 percent doubles).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `pupil.lens` | eyes | new | Large black pupil with our own highlight: a slanted lens-shaped cut-out up and left, plus one tiny dot. |
| `lid.upper` | eyes (sub-layer) | reuse | Upper lid cut, filled with the `shade` token and edged with a 5 px line. |
| `lid.lower` | eyes (sub-layer) | reuse | Lower lid lift for the cheek squeeze. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `fxout.sweat` | props | reuse | One drop at the temple, sliding. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `shade`, `mouth_in`, `drop`, `sick_bg`, `sick_eye`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`lid` 0.3, `tilt` -9, `lo` 0.12, `pr` 0.26, `px` 0.2, `py` 0.4, `bt` -12, `ba` 5, `frk` 0, `mw` 52, `mu` 3, `ml` 14, `cl` -3, `mr` 0.1, `wob` 2, `swt` 1, `swy` 0.5, `sick` 1.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | sway | pose above |
| 1300 | sway | `py` 0.5, `swy` 0.8 |
| 2600 | sway | `py` 0.4, `swy` 0.5 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 28.8 to 34.8 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 lid wedges, an open mouth fill, 1 sweat drop).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `lid.upper`, `lid.lower`, `brow.leaf`, `mouth.curve`, `fxout.sweat`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`.

# Rubber hose: Dizzy

Card `dizzy`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

Spirals spin in the eyes (opposite ways), uneven brows, a small wobbly pucker, the face sways side to side, stars orbit.

- Trigger: a shake, a fall, a spin dance.
- Type: loop (loop of 2800 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (off in this state).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `cheek.freckles` | cheeks | new | A kite of four brown dots under each outer eye. Replaces `cheek.blush` on this face. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `fxin.swirl` | eyes (sub-layer) | reuse | A spiral stroke that spins, one way per eye. |
| `fxout.sparkle` | props | reuse | White four-point stars with a line outline. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `mouth_in`, `freckle`, `spark`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`ss` 1, `blL` 3, `blR` 8, `mw` 30, `mu` 0, `ml` 16, `mr` 0.05, `mx` 6, `wob` 2.5, `spk` 0.8, `swy` 1.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | boing | pose above |
| 1400 | sway | `mx` -6 |
| 2800 | sway | `mx` 6 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 31.5 to 37.5 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 spiral eyes, an open mouth fill, 3 sparkles, 2 freckle sets).
- Memory: 50 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `brow.leaf`, `mouth.curve`, `fxin.swirl`, `fxout.sparkle`. New for this face: `eye.oval`, `nose.hook`, `cheek.freckles`.

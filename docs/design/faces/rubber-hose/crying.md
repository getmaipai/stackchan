# Rubber hose: Crying

Card `crying`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

Eyes narrow and slope, the mouth opens in a wail with a small tongue, blue streams run down both cheeks, the face trembles.

- Trigger: long sadness, a scolding, a dropped game.
- Type: loop (loop of 1400 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (off in this state).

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
| `mouth.chin` | mouth | new | A short curve under an open mouth. |
| `mouth.tongue` | mouth (sprite layer) | new | A small red-orange tongue at the bottom inside of the mouth. The only red on the face. |
| `fxout.tear` | props | reuse | Light blue `drop` token with a thin line outline. |
| `fxout.stream` | props | new | A tapered blue ribbon from the eye down the cheek. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `shade`, `mouth_in`, `tongue`, `freckle`, `drop`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`lid` 0.32, `tilt` -16, `pr` 0.34, `py` 0.4, `bl` 3, `bt` -20, `ba` 5, `frk` 0.6, `mw` 84, `mu` -6, `ml` 44, `cl` -6, `mr` 0.08, `mg` 1, `wrk` 1, `cry` 1, `shk` 0.6.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | boing | pose above |
| 700 | sway | `mw` 78, `ml` 38, `shk` 0.9 |
| 1400 | sway | `mw` 84, `ml` 44, `shk` 0.6 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 31.4 to 37.4 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 lid wedges, an open mouth fill, a tongue, 2 tear streams, 1 tear drop, 2 freckle sets, a chin curve).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `lid.upper`, `brow.leaf`, `mouth.curve`, `fxout.tear`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`, `cheek.freckles`, `mouth.chin`, `mouth.tongue`, `fxout.stream`.

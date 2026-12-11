# Rubber hose: Sleepy

Card `sleepy`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

Heavy half lids, slow blinks, drifting pupils, a small mouth that opens into a yawn with a tongue, floating Z marks.

- Trigger: late hour, long silence, low energy.
- Type: loop (loop of 8000 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (slow, 320 ms).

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
| `mouth.tongue` | mouth (sprite layer) | new | A small red-orange tongue at the bottom inside of the mouth. The only red on the face. |
| `fxout.z` | props | reuse | Z strokes floating up. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `shade`, `mouth_in`, `tongue`, `freckle`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`lid` 0.52, `tilt` -6, `pr` 0.32, `py` 0.3, `bl` -1, `bt` -6, `mw` 40, `mu` 6, `zzz` 0.7, `dr` 0.4.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | sway | pose above |
| 2400 | sway | `lid` 0.78, `bl` 2, `mw` 36, `mu` -3, `ml` 32, `mr` 0.05, `mg` 0.8 |
| 4400 | sway | `lid` 0.88, `ml` 34 |
| 5600 | sway | `lid` 0.52, `bl` -1, `mw` 40, `mu` 6, `ml` 8, `mg` 0 |
| 8000 | sway | `lid` 0.58 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 29.5 to 35.5 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 lid wedges, an open mouth fill, a tongue, 3 Z marks, 2 freckle sets).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `lid.upper`, `brow.leaf`, `mouth.curve`, `fxout.z`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`, `cheek.freckles`, `mouth.tongue`.

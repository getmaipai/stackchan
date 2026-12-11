# Rubber hose: Love

Card `love`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

Pink hearts replace the pupils and beat, brows arch softly, a big open smile with a tongue, tiny hearts rise.

- Trigger: emotion love, reaction love.
- Type: loop (loop of 1200 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (140 ms: 55 close, 85 open, 15 percent doubles).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `lid.upper` | eyes (sub-layer) | reuse | Upper lid cut, filled with the `shade` token and edged with a 5 px line. |
| `lid.lower` | eyes (sub-layer) | reuse | Lower lid lift for the cheek squeeze. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `cheek.freckles` | cheeks | new | A kite of four brown dots under each outer eye. Replaces `cheek.blush` on this face. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `mouth.chin` | mouth | new | A short curve under an open mouth. |
| `mouth.teeth` | mouth (sprite layer) | new | A white strip with thin dividers along the top inside of the mouth. |
| `mouth.tongue` | mouth (sprite layer) | new | A small red-orange tongue at the bottom inside of the mouth. The only red on the face. |
| `fxin.heart` | eyes (sub-layer) | reuse | A pink heart in the `flare` token replaces the pupil. |
| `fxout.heart` | props | new | Small pink hearts that rise and fade. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `shade`, `mouth_in`, `tongue`, `freckle`, `flare`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`lo` 0.3, `hs` 1, `bl` 6, `bt` -5, `ba` 9, `mw` 70, `mu` 6, `ml` 32, `mr` 0.2, `mt` 0.8, `mg` 0.7, `hrt` 1.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | boing | pose above |
| 600 | sway | `hs` 1.12 |
| 1200 | sway | `hs` 1 |

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 31.5 to 37.5 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: 2 lid wedges, 2 heart pupils, an open mouth fill, a teeth strip, a tongue, 3 floating hearts, 2 freckle sets, a chin curve).
- Memory: 6 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `lid.upper`, `lid.lower`, `brow.leaf`, `mouth.curve`, `fxin.heart`. New for this face: `eye.oval`, `nose.hook`, `cheek.freckles`, `mouth.chin`, `mouth.teeth`, `mouth.tongue`, `fxout.heart`.

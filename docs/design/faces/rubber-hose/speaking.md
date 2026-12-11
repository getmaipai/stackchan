# Rubber hose: Speaking

Card `speaking`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).

## Purpose and trigger

A friendly smile base. The mouth follows the voice through 10 mouth frames; brows nod a little on loud syllables.

- Trigger: the robot is talking.
- Type: loop (loop of 1600 ms).
- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` (140 ms: 55 close, 85 open, 15 percent doubles).

## Parts

| Part | Shelf | Status | What it draws here |
|---|---|---|---|
| `eye.oval` | eyes | new | Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside. |
| `pupil.lens` | eyes | new | Large black pupil with our own highlight: a slanted lens-shaped cut-out up and left, plus one tiny dot. |
| `brow.leaf` | brows | reuse + taper | The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most. |
| `nose.hook` | face (new shelf entry) | new | A small hook stroke with a dot at its tip. |
| `cheek.freckles` | cheeks | new | A kite of four brown dots under each outer eye. Replaces `cheek.blush` on this face. |
| `mouth.curve` | mouth | reuse + cubic | The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew. |
| `mouth.chin` | mouth | new | A short curve under an open mouth. |
| `mouth.teeth` | mouth (sprite layer) | new | A white strip with thin dividers along the top inside of the mouth. |
| `mouth.tongue` | mouth (sprite layer) | new | A small red-orange tongue at the bottom inside of the mouth. The only red on the face. |
| `mouth.frames` | mouth (sprite set) | new | 10 pre-drawn mouth pictures (104 by 60 px) swapped while talking. |

Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`, `mouth_in`, `tongue`, `freckle`. Names and values: [parts-and-presets.md](parts-and-presets.md).

## Parameters (pose at the start; unlisted channels keep their defaults)

`bl` 2.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). `L` or `R` after a name sets one eye only.

## Timeline

| t (ms) | ease in | what changes |
|---|---|---|
| 0 | sway | pose above |
| 800 | sway | `bl` 3 |
| 1600 | sway | `bl` 2 |

While the voice is on, a frame is picked every 85 to 150 ms and the mouth channels jump to it with `pop`; in silence the `rest` frame is held. The 10 frames are in the table on the [README](README.md#mouth-frames).

Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, `pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.

## Cost on the unit (estimate, not measured)

- Draw time: about 29.0 to 35.0 ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; this card adds: an open mouth fill, a teeth strip, a tongue, mouth frame swaps, 2 freckle sets, a chin curve).
- Memory: 0 KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.
- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.

## Shared shelf

Reuses from the tall-eyes engine: `brow.leaf`, `mouth.curve`. New for this face: `eye.oval`, `pupil.lens`, `nose.hook`, `cheek.freckles`, `mouth.chin`, `mouth.teeth`, `mouth.tongue`, `mouth.frames`.

# Rubber hose: parts, palette, channels, easing

One place for the definitions the cards use. Machine-readable copy: [rubber-hose.json](rubber-hose.json). Status: design. The tall-eyes shelf is described in [../twin-eyes/parts-and-presets.md](../twin-eyes/parts-and-presets.md).

## Parts

"Reuse" means the part id and shelf already exist in the tall-eyes engine and only parameters change. "New" needs a new entry.

| Part | Shelf | Status | Parameters | What it is |
|---|---|---|---|---|
| `eye.oval` | eyes | new | w 78, h 104, wide_bottom 0.05, line 6.5 | Big white egg-oval eye with a black line. Drawn as a bigger black ellipse under a smaller white one. Squashes in height for a blink; everything inside is clipped to it. |
| `pupil.lens` | eyes | new | r 0.3 of the short side times 1.2, lens 0.36 by 0.15 of r, dot 0.09 of r | A large black disc moving inside the white with the gaze. The highlight is a slanted lens-shaped cut-out up and left plus one tiny dot, both in `milk`. |
| `lid.upper` | eyes (sub-layer) | reuse | edge 5 | The shared cut, filled with `shade`, with a line along the edge. |
| `lid.lower` | eyes (sub-layer) | reuse | edge 5 | The shared cheek lift, filled with the face color. |
| `brow.leaf` | brows | reuse + taper | len 0.78 of eye width, thickness 7, arch 7 | The shared `brow.arc`, drawn as one filled leaf: fine ends, a thicker belly. |
| `nose.hook` | face | new | 12 px wide, line 3.6, tip dot 2.4 | A small hook stroke with a dot at the tip. |
| `cheek.freckles` | cheeks | new | 4 dots, radius 2.2 to 2.6, 8 to 11 px spread | A kite of brown dots under each outer eye. Replaces `cheek.blush` on this face. |
| `eye.squint_arc` | eyes | new | line 7, bow, feet | An arch (bow above 0) or a bow (below 0) with small ticks, swapped in for the white by `sq`. |
| `eye.bag` | eyes | new | 2 curves | Tired bags. |
| `mouth.curve` | mouth | reuse + cubic | width, upper and lower depth, corner lift, skew, roundness, line 5 | The shared curve, now a cubic outline with a dark inside. |
| `mouth.chin` | mouth | new | 24 px wide, line 3.4 | A short curve under an open mouth. |
| `mouth.teeth` | mouth sprite layer | new | up to 11 px tall, dividers every 14 px | A `milk` strip along the top inside of the mouth. |
| `mouth.tongue` | mouth sprite layer | new | rx 0.26 of width | A `tongue` ellipse at the bottom inside of the mouth. |
| `mouth.crease` | mouth | new | 2 brackets | Small brackets beside the corners. |
| `mouth.frames` | mouth sprite set | new | 10 frames, 104 by 60 px | Pre-drawn pictures for speech. |
| `hand.point` | props | new | mitten 46 by 36, finger 13 wide, thumb 11 wide | A white mitten with a pointing finger, slides in to the chin. |
| `fxin.heart`, `fxin.swirl` | eyes | reuse | | Heart pupil, spinning spiral. |
| `fxout.tear`, `.sweat`, `.z`, `.sparkle` | props | reuse | | Same props, recolored with `drop`, `line`, `spark`. |
| `fxout.stream`, `.dots`, `.vein`, `.heart`, `.icon`, `.waves` | props | new | | Tear stream, thought dots, anger puff, floating hearts, battery or wifi icon, sound arcs. |

## Palette (14 tokens, our names; face color is never dark)

| Token | Sunny (default) | Mint | Sky | Used for |
|---|---|---|---|---|
| `bg` | #ffd23c | #bff0d4 | #bfe2ff | the face field |
| `frame` | #ff7a5c | #ff9a8a | #ffb36b | the thin rounded frame |
| `line` | #141414 | #141414 | #141414 | outlines, brows, nose, icons |
| `ink` | #141414 | #141414 | #141414 | pupils, tooth dividers |
| `milk` | #fffaf0 | #fffaf0 | #fffaf0 | eye white, teeth, highlights, hand |
| `shade` | #ffc42a | #a8e4c2 | #a6d3f7 | upper lid |
| `mouth_in` | #1a1010 | #1a1010 | #1a1010 | inside of an open mouth |
| `tongue` | #f0483e | #f0483e | #f0483e | tongue, the only red |
| `drop` | #5db8ff | #5db8ff | #5db8ff | tears, sweat |
| `flare` | #ff6b8a | #ff6b8a | #ff6b8a | hearts, anger puff, offline slash |
| `spark` | #ffffff | #ffffff | #ffffff | sparkles |
| `freckle` | #7a3e12 | #7a3e12 | #7a3e12 | freckles |
| `sick_bg` | #d4e46a | #d4e46a | #d4e46a | screen tint when sick |
| `sick_eye` | #f4f9d0 | #f4f9d0 | #f4f9d0 | eye white tint when sick |

## Channels

Every channel keeps its value until a key changes it. `L` or `R` after a name sets one eye.

| Channel | Meaning | Default |
|---|---|---|
| `ew`, `eh`, `ey`, `gap`, `fy` | eye width and height, eye center y, gap between eye centers, whole-face y shift | 78, 104, 86, 112, 0 |
| `lid`, `tilt`, `lo` | upper lid closed 0 to 1, lid tilt in degrees (positive drops the inner corner), lower lid lift | 0, 0, 0 |
| `sq`, `sqb`, `sqf` | squint blend, bow (above 0 arch, below 0 bow), tick strength | 0, 1, 0 |
| `pr`, `px`, `py`, `wd` | pupil size, gaze x and y (minus 1 to 1), highlight strength | 0.3, 0, 0, 1 |
| `hs`, `ss`, `bag` | heart pupil size, spiral strength, bags | 0 |
| `bl`, `bt`, `ba`, `bw`, `bo` | brow lift (px), tilt (degrees), arch (px), thickness (px), opacity | 0, 0, 7, 7, 1 |
| `n`, `frk`, `wrk` | nose, freckles, mouth brackets | 1, 1, 0 |
| `mw`, `mu`, `ml`, `cl`, `sk`, `mr`, `mx` | mouth width, upper depth, lower depth, corner lift, right corner skew, roundness, x offset | 46, 8, 8, 0, 0, 0.3, 0 |
| `mt`, `mg`, `wob` | teeth, tongue, wobble | 0 |
| `hand` | pointing hand, 0 away to 1 at the chin | 0 |
| `tear`, `cry`, `jt`, `swt`, `zzz`, `dots`, `ang`, `spk`, `hrt`, `bat`, `wifi`, `wav` | effect strengths, 0 to 1 | 0 |
| `shk`, `swy`, `dim`, `sick`, `dr` | tremble, sway, screen dim, sick tint, gaze drift scale | 0, 0, 0, 0, 1 |

Mouth maths: the corners sit on a line at `cl` above the mouth center; the upper and lower lips are cubic curves whose middle is `mu` and `ml` px below that line; when `ml` is within 8 px of `mu` the inside fades out and the mouth is a line. Limits (checked by the generator): width at most 96, lower depth at most 52.

## Easing names

| Name | Spring | Use |
|---|---|---|
| `boing` | stiffness 420, damping 0.62 | state changes (about 8 percent overshoot, settles in about 350 ms) |
| `sway` | stiffness 140, damping 1.0 | slow loops |
| `pop` | stiffness 900, damping 0.55 | speech frames, startles |
| `snap` | stiffness 2600, damping 1.0 | darting, chatter |
| `cut` | none | instant |

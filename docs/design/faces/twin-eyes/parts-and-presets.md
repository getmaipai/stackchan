# Twin Eyes: parts, palette, channels, easing

One place for the definitions the cards use. Machine-readable copy: [twin-eyes.json](twin-eyes.json). Status: design. Nothing here is in the pack or the firmware yet.

## Parts (generic, parameterized, stored once)

Part ids are symbolic here. The pack tool assigns numbers: on a shelf that exists today (`eyes`, `brows`, `mouth`, `cheeks`) the next free id; the lid parts, inner effect parts and outer effect parts need a small new table because no shelf holds them (outer effects may use the existing mood props shelf) (see the engine page, step 2).

| Part | Shelf | Shapes | Parameters | What it is | Reused by |
|---|---|---|---|---|---|
| `eye.pebble` | eyes | 1 | w 64, h 84, n 3, egg 0.08, reach_px 16, spacing 124, rim_px 1.5 | A clean solid squircle (superellipse, exponent n), 8 percent narrower at the top than at the bottom, like a river pebble. No pupil, no iris, no glint: the eye is one flat color token plus a thin `rim` outline. Nothing is drawn inside it except by an inner effect part. | Every card. A second face changes only the parameters (size, n, egg, spacing). |
| `lid.upper` | eyes (sub-layer) | 1 | travel 0.7, angle_max 30 | A cut, not a drawn shape: a straight edge across the eye that rotates by `la` and covers 70 percent of the closing travel (`o`). Filled with `bg`, so it needs no color of its own. | Blink, sleepy, sad, angry, grumpy, wake, wink, quiet, bored, low battery. |
| `lid.lower` | eyes (sub-layer) | 1 | travel 0.3, bow 0.55 | The second cut, from the bottom: covers 30 percent of a blink and, with `lo`, lifts in an upward bow to make the happy crescent (^ ^). | Blink, happy, laugh, wink, proud, crying, yawn. |
| `brow.arc` | brows | 1 | w 42, stroke 6, gap 18, arch_px 7, gaze_follow 0.4 | One soft arc per eye, round caps, stroke 6 px (the same weight and round ends as the mouth). `bl` lifts it, `bt` tilts it (the inner end drops when positive), `ba` sets the arch. It is anchored to the resting eye top, not to the blinking or breathing eye, so it never jitters. Symmetric unless a card sets `L` and `R` apart. | Every card on a face that has brows. Off in the default Twin Eyes recipe. |
| `cheek.blush` | cheeks | 1 | rx 16, ry 8, max_alpha 0.55 | A soft ellipse under each eye at `ck` strength, in the `cheek` token. | Happy, laugh, love, wink, proud, shy. |
| `mouth.curve` | mouth | 1 | w 54, stroke 6, y 190, open_h 18 | One stroke-and-fill shape with four channels: `mb` bend, `mo` open, `mr` roundness, `mw` width. It morphs between five named shapes: closed smile, flat, frown, wide open D (laugh), round O (surprise, yawn). Speaking runs through closed, small, mid, wide and round, all by interpolation, never by a jump. | Every card on a face that has a mouth. Off in the default Twin Eyes recipe (`mouth.none`). |
| `fxin.heart` | eyes (sub-layer) | 1 | r 0.5 | A rounded heart in `prop_alt` filling the eye. Special effect only. | Love. |
| `fxin.star` | eyes (sub-layer) | 1 | r 0.55, points 5 | A five-point star with round joins in `glint`. Special effect only. | Star-struck. |
| `fxin.swirl` | eyes (sub-layer) | 1 | r 0.55, turns 1.5 | A spiral stroke that turns by a procedural spin (left one way, right the other). | Dizzy. |
| `fxin.x` | eyes (sub-layer) | 2 | r 0.5, stroke 7 | Two thick strokes in `ink`. | X eyes. |
| `fxout.question` | props | 2 | h 34, bob_ms 1400 | A hooked stroke and a dot beside the right eye; bobs 3 px. Drawn from strokes, no font glyph. | Thinking, confused. |
| `fxout.z` | props | 3 | count 3, rise_ms 2400 | Z strokes that float up and fade, staggered; small and still when `es` is small. | Sleepy, sleeping. |
| `fxout.bubble` | props | 1 | grow_ms 2000 | A ring that grows then pops. | Snooze. |
| `fxout.tear` | props | 1 | fall_ms 1600 | A drop that forms under the eye, falls and fades, then repeats. | Crying. |
| `fxout.sweat` | props | 1 |  | One drop at the side of the head with a slow slide. | Scared, sick. |
| `fxout.sparkle` | props | 3 | count 3, twinkle_ms 900 | Three four-point sparks that twinkle at the corners. | Star-struck, excited. |

## Palette (17 color tokens, our names)

Same count as every recipe (17). Slot order is the order below; the packer maps it to the existing palette slots. Lids use `bg`, so a lid needs no color of its own.

| Token | `dusk` (Twin Eyes) | `moss` (Bramble) | Used for |
|---|---|---|---|
| `bg` | #14101f | #0f1a14 | screen and lid cut |
| `band` | #1d1730 | #15261c | lower shade band |
| `eye` | #f2c14e | #b8e07a | eye fill |
| `eye_dim` | #8a6b2a | #5d7a3a | sleepy, sleeping, low battery, quiet |
| `eye_warm` | #ff9a5c | #f0d86a | happy, laugh, love, excited |
| `eye_cool` | #8fb7ff | #7fd1b9 | sad, dizzy |
| `eye_hot` | #ff6b4a | #ff8a5a | angry |
| `rim` | #ffe9a8 | #e6f5b8 | eye outline |
| `glint` | #fff7e0 | #f6ffe0 | star and swirl effects, sparkle |
| `glint_soft` | #ffe2a0 | #d9f0a8 | sparkle (small) |
| `brow` | #e9d9ff | #cfe8c0 | brows |
| `cheek` | #ff7a90 | #ff9a8a | cheeks |
| `mouth` | #ffcf8a | #f0c88a | mouth stroke |
| `mouth_in` | #3a1f2e | #2a1a1a | open mouth fill |
| `prop` | #8fb7ff | #7fd1b9 | props (cool) |
| `prop_alt` | #ff5d73 | #ff8a5a | heart glint, props (warm) |
| `ink` | #0a0812 | #08100b | outlines and shadows |

## Channels (what a preset can drive)

| Channel | Part kind | Meaning | Default | Today (live Big eyes pose number) |
|---|---|---|---|---|
| `o` | lid | open, 0 shut to 1 open (both lids) | 1 | `MKM_PS_LID` and the lid sequence |
| `sx` | eye | width, permille | 1000 | `MKM_PS_SW` |
| `sy` | eye | height, permille | 1000 | `MKM_PS_SH` |
| `gx` | eye | gaze x, -100 to 100 | 0 | `MKM_PS_GX` |
| `gy` | eye | gaze y, -100 to 100 | 0 | `MKM_PS_GY` |
| `la` | lid | upper lid angle, degrees (+ drops the inner corner) | 0 | `MKM_PS_SLANT` |
| `lo` | lid | lower lid lift, 0 to 1 | 0 | none |
| `c` | eye | color token | eye | `tint` (3 colors, eased) |
| `gl` | fxin | inner effect kind (none, heart, star, swirl, x) | none | none (the heart is its own thing) |
| `js` | fxin | inner effect size, permille | 1000 | none |
| `jx` | fxin | inner effect x, -1 to 1 of the half width | 0 | none |
| `jy` | fxin | inner effect y, -1 to 1 of the half height | 0 | none |
| `ek` | fxout | outer effect kind (none, question, z, bubble, tear, sweat, sparkle) | none | none |
| `es` | fxout | outer effect size, permille | 1000 | none |
| `ea` | fxout | outer effect alpha, 0 to 1 | 1 | none |
| `bl` | brow | brow lift, -1 to 1 | 0 | `MKM_PS_BLIFT` |
| `bt` | brow | brow tilt, degrees (+ drops the inner end) | 0 | `MKM_PS_BTILT` |
| `ba` | brow | brow arch, -1 flat-down to 1 high arch | 0.3 | none |
| `ck` | cheek | blush strength, 0 to 1 | 0 | `MKM_PS_CHEEK` |
| `mb` | mouth | mouth bend, -1 frown to 1 smile | 0.25 | `MKM_MS_BEND` |
| `mo` | mouth | mouth open, 0 to 1 | 0 | the voice `open` |
| `mr` | mouth | mouth roundness, 0 wide to 1 round O | 0 | none |
| `mw` | mouth | mouth width, permille | 1000 | none |

Pose numbers named `MKM_*` are in `maipai_kitmotion_core.h` (created by SF229, extended by SF238 and SF245). Channels marked none have no counterpart in code.

## Easing names (ours)

| Name | Formula (u runs 0 to 1 across the segment) | Use |
|---|---|---|
| `glide` | smootherstep, 6u^5 - 15u^4 + 10u^3 | steady moves (gaze, tint, lids rising) |
| `hush` | half cosine, (1 - cos(pi u)) / 2 | slow loops and gentle settles |
| `snap` | 1 - 2^(-10u), then clamped to 1 | fast starts that slow late (blink close, pop, beat) |
| `settle` | 1 - e^(-5u) (cos 8u + 0.625 sin 8u) | arrives with a small overshoot of about 5 percent; the same feel as a spring with k near 1800 and zeta 0.52 |
| `tick` | holds the old value, jumps at the end | discrete swaps (glint part, tint token at a cut) |

The existing core has one easing, smoothstep `3u^2 - 2u^3` (`mkm_ease`), and springs. `glide` and `hush` are new curves; `settle` is a closed form of a damped spring so a key table can name it.

## Face rules (owner) and our gaze and lid rules

- **Reach.** Gaze 100 is 16 px (the live path uses 10 px). A part parameter `reach_px`, so a small face can ask for less.
- **Lead eye.** The eye on the side the gaze moves toward starts 40 ms before the other. The player samples `gx` 40 ms late for the trailing eye.
- **Clean eyes (owner rule).** No pupils, no irises, no glints, ever. An eye holds nothing inside it except an inner effect part (heart, star, swirl, X), used only by special-effect cards. Effects outside the eyes (question mark, z, bubble, tear, sweat, sparkle, blush) are separate parts.
- **Brows and mouth.** One stroke weight (6 px) and round ends for both, matching the eye corner radius. The brow is anchored to the resting eye top so blinks and breathing never move it. Both are symmetric unless a card sets `L` and `R` apart (wink, side look, thinking, confused, proud, silly). Mouth shapes: closed smile, flat, frown, wide D, round O, interpolated, never swapped.
- **Lids.** The upper lid covers 70 percent of a close and the lower lid 30 percent. The closing eye widens 4 percent (`sx` 1040). Blink closes in 70 ms (snap) and opens in 130 ms (settle).
- **Overlays.** `drift`, `breathe`, `blink` and `voice` run on top of any card that lists them. Each card says which.

## Presets are keyed to parts, not to faces

A preset is `{part kind, channels, keys, loop or once}`. A card composes up to seven of them (`eye.*`, `lid.*`, `fxin.*`, `fxout.*`, `brow.*`, `cheek.*`, `mouth.*`). The preset names are listed on each card. A recipe never names a preset: the engine binds the state (happy, sleepy, ...) to each part kind's preset of that state. Any recipe whose parts are of those kinds plays them.

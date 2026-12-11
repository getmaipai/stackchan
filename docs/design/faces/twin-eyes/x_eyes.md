# Twin Eyes: X eyes

Card `x_eyes`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Special effect: a bold X in each eye, dim tint, brows slightly tilted, a small wavy mouth, a slow sway.

- Trigger: tipped over, hardware fault, a crash.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 2000 ms.
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.x_eyes` | eye.pebble | `gx`, `c` |
| `fxin.x_eyes` | fxin.* (inner effect part) | `gl`, `js` |
| `brow.x_eyes` | brow.arc | `bl`, `bt` |
| `mouth.x_eyes` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Special-effect eyes (inner effect part swap): `fxin.x`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | gx | c | gl | js | bl | bt | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 160 | snap | - | eye_dim | x | 1300 | -0.2 | -8 | -0.3 | 0.2 | 0.4 | 650 |

Loop (period 2000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | gx | c | gl | js | bl | bt | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 1000 | hush | 10 | - | - | - | - | - | - | - | - | - |
| 2000 | hush | 0 | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `gx` 0, `c` eye, `gl` none, `js` 1000, `bl` 0, `bt` 0, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

In 160 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No X eyes in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 11 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 42 bytes (estimate, not measured).
- Shapes in the worst frame: 6 of the live cap of 24 eye shapes (two eyes, two lid cuts, two inner effects). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

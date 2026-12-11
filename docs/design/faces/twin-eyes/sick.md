# Twin Eyes: Sick

Card `sick`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Cool tint, droopy eyes, brows tilt up at the inner end, a wavering mouth, one sweat drop, a slow sway.

- Trigger: low-power fault state, overheating.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 2800 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.sick` | eye.pebble | `sy`, `gx`, `gy`, `c` |
| `lid.sick` | lid.upper + lid.lower | `o`, `la` |
| `fxout.sick` | fxout.* (outer effect part) | `ek`, `ea` |
| `brow.sick` | brow.arc | `bl`, `bt` |
| `mouth.sick` | mouth.curve | `mb`, `mw` |

Outer effect parts (outside the eyes): `fxout.sweat`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gx | gy | la | c | ek | ea | bl | bt | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | 0 | - | - | - | - |
| 500 | glide | 0.65 | 950 | - | 30 | -6 | eye_cool | sweat | 0.85 | 0.3 | -10 | -0.5 | 650 |

Loop (period 2800 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gx | gy | la | c | ek | ea | bl | bt | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 700 | hush | - | - | 12 | - | - | - | - | - | - | - | -0.2 | - |
| 1400 | hush | - | - | 0 | - | - | - | - | - | - | - | -0.5 | - |
| 2100 | hush | - | - | -12 | - | - | - | - | - | - | - | -0.2 | - |
| 2800 | hush | - | - | 0 | - | - | - | - | - | - | - | -0.5 | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gx` 0, `gy` 0, `la` 0, `c` eye, `ek` none, `ea` 1, `bl` 0, `bt` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 500 ms (glide). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No sick face in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 7 with 20 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 68 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

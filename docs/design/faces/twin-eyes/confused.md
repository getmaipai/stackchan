# Twin Eyes: Confused

Card `confused`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Mismatched eyes (left small and low, right big), brows opposed, a flat off-center mouth, a small question mark.

- Trigger: a request the brain could not parse.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 1600 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.confused` | eye.pebble | `sx`, `sy`, `gx`, `gy` |
| `lid.confused` | lid.upper + lid.lower | `la` |
| `fxout.confused` | fxout.* (outer effect part) | `ek`, `es`, `ea` |
| `brow.confused` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.confused` | mouth.curve | `mb`, `mw` |

Outer effect parts (outside the eyes): `fxout.question`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gx | gy | la | ek | es | ea | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | 0 | - | - | - | - | - |
| 300 | settle | L: 940, R: 1080 | L: 880, R: 1100 | -30 | -30 | L: 6, R: -6 | question | 800 | 1 | L: -0.4, R: 0.8 | L: 12, R: -6 | R: 0.6 | -0.15 | 520 |

Loop (period 1600 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gx | gy | la | ek | es | ea | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 800 | hush | - | - | -36 | - | - | - | - | - | - | - | - | - | - |
| 1600 | hush | - | - | -30 | - | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gx` 0, `gy` 0, `la` 0, `ek` none, `es` 1000, `ea` 1, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 300 ms (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

Per-eye size and the question-mark part are new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 21 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 62 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

# Twin Eyes: Bored (flat lines)

Card `bored`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Eyes thin to flat lines, brows low, a flat mouth, the gaze rolls slowly side to side.

- Trigger: nothing happened for 10 minutes while awake.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 6000 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.bored` | eye.pebble | `sx`, `gx`, `gy` |
| `lid.bored` | lid.upper + lid.lower | `o` |
| `brow.bored` | brow.arc | `bl`, `ba` |
| `mouth.bored` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx | gx | gy | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - |
| 500 | hush | 0.14 | 1100 | - | 6 | -0.3 | 0 | -0.05 | 500 |

Loop (period 6000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sx | gx | gy | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - |
| 2000 | hush | - | - | 30 | - | - | - | - | - |
| 4000 | hush | - | - | -30 | - | - | - | - | - |
| 6000 | hush | - | - | 0 | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sx` 1000, `gx` 0, `gy` 0, `bl` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 500 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No bored pose in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 6 with 10 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 44 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

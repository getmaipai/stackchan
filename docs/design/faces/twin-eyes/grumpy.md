# Twin Eyes: Grumpy

Card `grumpy`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

A mild anger: both upper lids half down and slightly slanted, brows low and flat, gaze slightly down, a small frown.

- Trigger: a repeated request, low mood setting.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 4400 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.grumpy` | eye.pebble | `sy`, `gx`, `gy` |
| `lid.grumpy` | lid.upper + lid.lower | `o`, `la` |
| `brow.grumpy` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.grumpy` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gx | gy | la | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 420 | glide | 0.6 | 940 | - | 14 | 10 | -0.4 | 8 | 0 | -0.35 | 700 |

Loop (period 4400 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gx | gy | la | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 2200 | hush | - | - | 14 | - | - | - | - | - | - | - |
| 4400 | hush | - | - | 0 | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gx` 0, `gy` 0, `la` 0, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 420 ms (glide). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No grumpy pose in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 11 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 42 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

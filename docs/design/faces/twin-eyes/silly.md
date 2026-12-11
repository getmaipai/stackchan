# Twin Eyes: Silly (dance face)

Card `silly`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Eyes drift toward each other (cross-eyed) with a wobble, one lid half, a wide open mouth.

- Trigger: dance word silly.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 600 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.silly` | eye.pebble | `sx`, `gx`, `gy` |
| `lid.silly` | lid.upper + lid.lower | `o` |
| `mouth.silly` | mouth.curve | `mb`, `mo`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx | gx | gy | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - |
| 240 | settle | R: 0.7 | 1040 | L: 70, R: -70 | - | 0.6 | 0.5 | 900 |

Loop (period 600 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sx | gx | gy | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - |
| 300 | hush | - | - | L: 60, R: -60 | -6 | - | - | - |
| 600 | hush | - | - | L: 70, R: -70 | 4 | - | - | - |

Defaults for any channel never set: `o` 1, `sx` 1000, `gx` 0, `gy` 0, `mb` 0.25, `mo` 0, `mw` 1000.

## Blend in

In 240 ms (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Dance flags include silly and tongue (`maipai_bigeye_core.h:785`). Eyes with opposite gaze need the per-eye split.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 13 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 46 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

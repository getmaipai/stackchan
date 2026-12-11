# Twin Eyes: Listening

Card `listening`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Lean in: eyes grow 6 percent wide and 8 percent tall, gaze lifts a little, brows lift, the mouth stays a small smile.

- Trigger: listen detect (wake word heard), until the person stops.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 3600 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.listening` | eye.pebble | `sx`, `sy`, `gy` |
| `brow.listening` | brow.arc | `bl`, `ba` |
| `mouth.listening` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gy | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - |
| 260 | settle | 1060 | 1080 | -14 | 0.35 | 0.5 | 0.2 | 800 |

Loop (period 3600 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gy | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - |
| 1800 | hush | - | 1092 | - | - | - | - | - |
| 3600 | hush | - | 1080 | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gy` 0, `bl` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 260 ms (settle) from whatever was showing. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

The live path keeps the emotion while listening and changes nothing (`maipai_kitface_core.h:193`). The lean-in is new data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 9 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 38 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

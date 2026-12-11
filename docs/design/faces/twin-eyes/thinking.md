# Twin Eyes: Thinking (question mark)

Card `thinking`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Gaze up and to the side, the right lid half, the right brow up; a question mark floats beside the eye.

- Trigger: thinking (brain turn running).
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 1800 ms.
- Overlays that run on top: `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.thinking` | eye.pebble | `sx`, `gx`, `gy` |
| `lid.thinking` | lid.upper + lid.lower | `o`, `la` |
| `fxout.thinking` | fxout.* (outer effect part) | `ek`, `es`, `ea` |
| `brow.thinking` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.thinking` | mouth.curve | `mb`, `mw` |

Outer effect parts (outside the eyes): `fxout.question`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx | gx | gy | la | ek | es | ea | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | 0 | - | - | - | - | - |
| 320 | settle | R: 0.9 | 980 | -70 | -70 | R: -8 | question | 1000 | 1 | L: -0.1, R: 0.8 | L: 4 | R: 0.6 | 0 | 600 |

Loop (period 1800 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sx | gx | gy | la | ek | es | ea | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 900 | hush | - | - | -58 | -66 | - | - | - | - | - | - | - | - | - |
| 1800 | hush | - | - | -70 | -70 | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sx` 1000, `gx` 0, `gy` 0, `la` 0, `ek` none, `es` 1000, `ea` 1, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 320 ms (settle); the question mark fades in over the same time. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Live path has the doubt pose and three waving dots (`dots`); no question-mark part exists. The outer effect part is new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 19 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 58 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

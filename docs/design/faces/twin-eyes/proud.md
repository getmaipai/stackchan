# Twin Eyes: Proud

Card `proud`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Chin up: gaze lifts, upper lids half, lower lid up a little, brows lifted, a wide smile.

- Trigger: a task finished, a game won against the robot.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 3000 ms.
- Overlays that run on top: `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.proud` | eye.pebble | `gy`, `c` |
| `lid.proud` | lid.upper + lid.lower | `o`, `lo` |
| `brow.proud` | brow.arc | `bl`, `ba` |
| `cheek.proud` | cheek.blush | `ck` |
| `mouth.proud` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | gy | lo | c | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 320 | settle | 0.78 | -30 | 0.2 | eye_warm | 0.5, R: 0.7 | 0.7 | 0.6 | 0.65 | 950 |

Loop (period 3000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | gy | lo | c | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 1500 | hush | - | -26 | - | - | - | - | - | - | - |
| 3000 | hush | - | -30 | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `gy` 0, `lo` 0, `c` eye, `bl` 0, `ba` 0.3, `ck` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 320 ms (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No proud pose in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 12 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 44 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

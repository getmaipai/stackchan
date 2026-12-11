# Twin Eyes: Shy

Card `shy`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Gaze drops to one side, eyes a little smaller, strong blush, brows tilt up at the inner end, a small smile.

- Trigger: a compliment, a stranger looks long.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 1800 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.shy` | eye.pebble | `sx`, `sy`, `gx`, `gy`, `c` |
| `brow.shy` | brow.arc | `bl`, `bt` |
| `cheek.shy` | cheek.blush | `ck` |
| `mouth.shy` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gx | gy | c | bl | bt | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 360 | settle | 930 | 940 | -60 | 50 | eye_warm | 0.3 | -8 | 1 | 0.4 | 450 |

Loop (period 1800 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gx | gy | c | bl | bt | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 900 | hush | - | - | -20 | 40 | - | - | - | - | - | - |
| 1800 | hush | - | - | -60 | 50 | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gx` 0, `gy` 0, `c` eye, `bl` 0, `bt` 0, `ck` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 360 ms (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No shy pose in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 14 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

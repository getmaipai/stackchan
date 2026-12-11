# Twin Eyes: Angry

Card `angry`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Inner lid corners drop hard, eyes narrow, warm red tint, brows slant down to the middle, a flat frown.

- Trigger: emotion angry (4).
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 3000 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.angry` | eye.pebble | `sx`, `sy`, `gx`, `gy`, `c` |
| `lid.angry` | lid.upper + lid.lower | `o`, `la` |
| `brow.angry` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.angry` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx | sy | gx | gy | la | c | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 150 | snap | 0.7 | 1050 | 900 | 0 | 6 | 22 | eye_hot | -0.5 | 16 | -0.1 | -0.5 | 850 |

Loop (period 3000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sx | sy | gx | gy | la | c | bl | bt | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 1500 | hush | - | 1060 | - | - | - | - | - | - | - | - | - | - |
| 3000 | hush | - | 1050 | - | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sx` 1000, `sy` 1000, `gx` 0, `gy` 0, `la` 0, `c` eye, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 150 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Slant and angry tint exist in the live pose (`mkm_live_in_t.pose` slant, `tint`). The lid curve and the brow tilt are new data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 14 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

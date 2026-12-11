# Twin Eyes: Excited (dance face)

Card `excited`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Wide eyes, a 3 Hz bounce, outer sparkles, a big open smile.

- Trigger: dance word excited.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 330 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.excited` | eye.pebble | `sx`, `sy`, `gy`, `c` |
| `lid.excited` | lid.upper + lid.lower | `lo` |
| `fxout.excited` | fxout.* (outer effect part) | `ek`, `es` |
| `brow.excited` | brow.arc | `bl`, `ba` |
| `mouth.excited` | mouth.curve | `mb`, `mo`, `mw` |

Outer effect parts (outside the eyes): `fxout.sparkle`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gy | lo | c | ek | es | bl | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 120 | snap | 1100 | 1120 | - | 0.15 | eye_warm | sparkle | 800 | 0.6 | 0.7 | 0.9 | 0.5 | 1050 |

Loop (period 330 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gy | lo | c | ek | es | bl | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 160 | hush | - | - | -10 | - | - | - | - | - | - | - | - | - |
| 330 | hush | - | - | 2 | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gy` 0, `lo` 0, `c` eye, `ek` none, `es` 1000, `bl` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mw` 1000.

## Blend in

In 120 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The word is a flag row in the live code table (`maipai_dance_ladder_core.h:405`). The sparkle effect and the bounce numbers are new data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 13 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 46 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

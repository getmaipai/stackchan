# Twin Eyes: Happy arcs

Card `happy`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

The lower lid lifts into a crescent (the eyes smile: ^ ^), warm tint, blush fades in, brows lift with a soft arch, wide smile.

- Trigger: emotion happy (1), reaction happy.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 1800 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.happy` | eye.pebble | `sx`, `sy`, `gy`, `c` |
| `lid.happy` | lid.upper + lid.lower | `lo` |
| `brow.happy` | brow.arc | `bl`, `ba` |
| `cheek.happy` | cheek.blush | `ck` |
| `mouth.happy` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gy | lo | c | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 240 | settle | 1030 | 1000 | -4 | 0.88 | eye_warm | 0.35 | 0.6 | 0.8 | 0.9 | 1100 |

Loop (period 1800 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gy | lo | c | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - |
| 900 | hush | - | 1015 | - | - | - | - | - | 1 | - | - |
| 1800 | hush | - | 1000 | - | - | - | - | - | 0.8 | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gy` 0, `lo` 0, `c` eye, `bl` 0, `ba` 0.3, `ck` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 240 ms (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

A live pose per emotion exists as a code table (`maipai_bigeye_core.h:132`: lid, slant, cheek, tint). The lower-lid crescent (`lo`) is new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 14 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

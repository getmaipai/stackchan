# Twin Eyes: Look around

Card `look_around`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

A slow scan: left, right, down, home.

- Trigger: idle for more than 20 s with nobody seen.
- Type: loop (runs until the state changes).
- Loop period: 6000 ms.
- Overlays that run on top: `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.look_around` | eye.pebble | `gx`, `gy` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 6000 ms; the last row equals the first):

| t (ms) | ease in | gx | gy |
|---|---|---|---|
| 0 | glide | - | - |
| 500 | snap | -100 | -8 |
| 1500 | hush | - | - |
| 2100 | glide | 100 | -20 |
| 3100 | hush | - | - |
| 3550 | glide | 0 | 80 |
| 4300 | hush | - | - |
| 4900 | settle | 0 | 0 |
| 6000 | hush | - | - |

Defaults for any channel never set: `gx` 0, `gy` 0.

## Blend in

Starts from the current gaze. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Gaze channels exist; no sequence, no lead-eye lag.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 9 with 8 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 52 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

# Twin Eyes: Idle

Card `idle`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Alive but quiet. The face seen most of the day: round pebble eyes, a soft arch brow, a small smile.

- Trigger: neutral, nothing else set.
- Type: loop (runs until the state changes).
- Loop period: 6400 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.idle` | eye.pebble | `sy`, `gx`, `gy` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 6400 ms; the last row equals the first):

| t (ms) | ease in | sy | gx | gy |
|---|---|---|---|---|
| 0 | glide | - | - | - |
| 3200 | hush | 1012 | 22 | -6 |
| 6400 | hush | 1000 | 0 | 0 |

Defaults for any channel never set: `sy` 1000, `gx` 0, `gy` 0.

## Blend in

From any state the outgoing values ease to the first key over 280 ms (glide). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Big eyes live path: drift, blink and breathing run in idle (`L.idle`, `mkm_live_run`). Twin Eyes needs the preset player; the overlays reuse the existing drift and blink scheduler.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 3 with 6 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 24 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

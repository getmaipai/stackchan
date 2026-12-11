# Twin Eyes: Wink

Card `wink`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

The right eye closes into a crescent for 600 ms with a blush lift; the left eye widens slightly.

- Trigger: reaction wink, dance wink flag, a long press.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: `drift`, `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.wink` | eye.pebble | `sy` |
| `lid.wink` | lid.upper + lid.lower | `o`, `lo` |
| `brow.wink` | brow.arc | `bl` |
| `cheek.wink` | cheek.blush | `ck` |
| `mouth.wink` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | lo | bl | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - |
| 130 | snap | R: 0.04 | L: 1040 | R: 0.9 | L: 0.4, R: -0.3 | R: 1 | 0.8 | 1000 |
| 750 | hush | - | - | - | - | - | - | - |
| 950 | settle | R: 1 | L: 1000 | R: 0 | L: 0, R: 0 | R: 0 | 0.25 | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `lo` 0, `bl` 0, `ck` 0, `mb` 0.25, `mw` 1000.

## Blend in

Layered over the current state for 950 ms, then it hands back. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Live path: `wink_start` shuts the right eye for 900 ms; dance word flags include wink (`maipai_bigeye_core.h:785`). The crescent and the brow and mouth part are new data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 4 with 15 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 46 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

# Twin Eyes: Yawn

Card `yawn`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Lids squeeze into arcs while the mouth opens wide and round, then both release.

- Trigger: tired state, every few minutes.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.yawn` | eye.pebble | `sy` |
| `lid.yawn` | lid.upper + lid.lower | `o`, `lo` |
| `brow.yawn` | brow.arc | `bl`, `ba` |
| `mouth.yawn` | mouth.curve | `mo`, `mr`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | lo | bl | ba | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - |
| 500 | hush | 0.3 | 960 | 0.3 | 0.3 | 0.6 | 0.9 | 0.7 | 650 |
| 1500 | hush | - | - | - | - | - | - | - | - |
| 2100 | settle | 1 | 1000 | 0 | 0 | 0.3 | 0 | 0 | 1000 |

Defaults for any channel never set: `o` 1, `sy` 1000, `lo` 0, `bl` 0, `ba` 0.3, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

Layered over tired or idle; returns to the state under it. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The live path has a yawn mouth (`mkm_yawn_open`, tired only). The eye squeeze is new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 4 with 16 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

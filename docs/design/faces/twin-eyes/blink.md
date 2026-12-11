# Twin Eyes: Blink

Card `blink`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

A single asymmetric blink: quick close, short hold, slower settle open. The upper lid does 70 percent of the travel and the lower lid 30 percent.

- Trigger: the blink scheduler; a one-shot on a pat.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.blink` | eye.pebble | `sx` |
| `lid.blink` | lid.upper + lid.lower | `o` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx |
|---|---|---|---|
| 0 | glide | - | - |
| 70 | snap | 0 | 1040 |
| 110 | hush | - | - |
| 240 | settle | 1 | 1000 |

Defaults for any channel never set: `o` 1, `sx` 1000.

## Blend in

Layered on top of the running state (acts on `o` and `sx` only). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Live path already blinks (`mkm_blink_factor`, first blink at 2.5 s). Timing there is fixed code; the Twin Eyes curve (70 ms close, 130 ms settle) is data and needs the preset player.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 4 with 4 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 24 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

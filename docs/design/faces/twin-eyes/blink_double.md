# Twin Eyes: Double blink

Card `blink_double`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Two quick blinks. Reads as "yes?" with no other movement.

- Trigger: about 1 blink in 6; on wake-word accept.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `lid.blink_double` | lid.upper + lid.lower | `o` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o |
|---|---|---|
| 0 | glide | - |
| 60 | snap | 0 |
| 100 | hush | - |
| 170 | glide | 0.9 |
| 230 | hush | - |
| 285 | snap | 0 |
| 320 | hush | - |
| 440 | settle | 1 |

Defaults for any channel never set: `o` 1.

## Blend in

Same layering as Blink. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

Only a single blink exists in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 8 with 4 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 40 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

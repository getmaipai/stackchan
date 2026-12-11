# Twin Eyes: Look up

Card `look_up`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

A quick glance, a short hold, and back. The eye on the side of travel leads by 40 ms.

- Trigger: a tap on the head, or a person taller than the camera view; also the host gaze command.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.look_up` | eye.pebble | `gx`, `gy` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | gx | gy |
|---|---|---|---|
| 0 | glide | - | - |
| 220 | snap | 0 | -100 |
| 1220 | hush | - | - |
| 1580 | settle | 0 | 0 |

Defaults for any channel never set: `gx` 0, `gy` 0.

## Blend in

Starts from the current gaze, returns with a small overshoot (settle). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The gaze channels exist on the live path (`self.face.gaze`, -100 to 100, 10 px at the edge). There is no glance preset, no lead-eye lag, and sprite faces answer `applied` false.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 4 with 4 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 24 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

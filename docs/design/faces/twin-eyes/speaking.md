# Twin Eyes: Speaking

Card `speaking`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

The emotion stays. The mouth runs through five shapes (closed, small, mid, wide, round) with the voice level; the eyes pulse up to 3 percent in height; brows bob slightly.

- Trigger: speaking (voice level from the host).
- Type: loop (runs until the state changes).
- Loop period: 800 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`, `voice`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.speaking` | eye.pebble | `gy` |
| `brow.speaking` | brow.arc | `bl` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 800 ms; the last row equals the first):

| t (ms) | ease in | gy | bl |
|---|---|---|---|
| 0 | glide | - | - |
| 400 | hush | -4 | 0.12 |
| 800 | hush | 0 | 0 |

Defaults for any channel never set: `gy` 0, `bl` 0.

## Blend in

A layer over the current emotion preset: the `voice` overlay adds to `sy`, `mo`, `mr` and `mw`. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Voice level and mouth open exist (`mkm_live_t.open`, attack 40 ms, release 105 ms). The five mouth shapes and the eye pulse are new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 3 with 4 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 20 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

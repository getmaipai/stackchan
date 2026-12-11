# Twin Eyes: Idle, wide

Card `idle_wide`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Wide, low eyes (width 118 percent, height 84 percent): a calm, content look.

- Trigger: idle pose variant.
- Type: loop (runs until the state changes).
- Loop period: 7600 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.idle_wide` | eye.pebble | `sx`, `sy`, `gx` |
| `brow.idle_wide` | brow.arc | `ba` |
| `mouth.idle_wide` | mouth.curve | `mb` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 7600 ms; the last row equals the first):

| t (ms) | ease in | sx | sy | gx | ba | mb |
|---|---|---|---|---|---|---|
| 0 | glide | 1180 | 840 | - | 0.2 | 0.4 |
| 3800 | hush | 1190 | - | -16 | - | - |
| 7600 | hush | 1180 | - | 0 | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gx` 0, `ba` 0.3, `mb` 0.25.

## Blend in

Eases in over 400 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

Same as the tall idle pose: data only, needs the player.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 3 with 8 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 28 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

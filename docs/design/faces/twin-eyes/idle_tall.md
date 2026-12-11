# Twin Eyes: Idle, tall bars

Card `idle_tall`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

The same eye part stretched into tall bars (width 82 percent, height 116 percent). Shows that a pose is only parameters.

- Trigger: idle pose variant (poses rotate about every 30 s).
- Type: loop (runs until the state changes).
- Loop period: 7000 ms.
- Overlays that run on top: `drift`, `breathe`, `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.idle_tall` | eye.pebble | `sx`, `sy`, `gx` |
| `mouth.idle_tall` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 7000 ms; the last row equals the first):

| t (ms) | ease in | sx | sy | gx | mb | mw |
|---|---|---|---|---|---|---|
| 0 | glide | 820 | 1160 | - | 0.2 | 800 |
| 3500 | hush | - | 1175 | 18 | - | - |
| 7000 | hush | - | 1160 | 0 | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gx` 0, `mb` 0.25, `mw` 1000.

## Blend in

Eases in over 400 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No idle pose rotation exists. Needs the preset player and a scheduler that picks an idle pose.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 3 with 8 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 28 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

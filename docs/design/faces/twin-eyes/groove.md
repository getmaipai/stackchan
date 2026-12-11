# Twin Eyes: Dance groove

Card `groove`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

On each beat both eyes squash down 6 percent and the gaze steps to the other side; the smile widens on the beat.

- Trigger: a dance is playing (beat clock from the dance session).
- Type: loop (runs until the state changes).
- Loop period: 1000 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.groove` | eye.pebble | `sy`, `gx` |
| `mouth.groove` | mouth.curve | `mb` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 1000 ms; the last row equals the first):

| t (ms) | ease in | sy | gx | mb |
|---|---|---|---|---|
| 0 | snap | 940 | -60 | 0.7 |
| 250 | settle | 1000 | - | 0.4 |
| 500 | snap | 940 | 60 | 0.7 |
| 750 | settle | 1000 | - | 0.4 |
| 1000 | snap | 940 | -60 | 0.7 |

Defaults for any channel never set: `sy` 1000, `gx` 0, `mb` 0.25.

## Blend in

Beat-locked: the period scales to the beat (shown at 120 bpm). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

A gaze handed to the live face on each beat exists (`beat_dance.h:149`). The squash on the beat and the retiming by bpm are new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 13 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 46 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

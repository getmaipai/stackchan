# Twin Eyes: Surprised

Card `surprised`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Eyes pop wide and tall in 90 ms and settle back 6 percent with overshoot; brows jump; mouth becomes a small round O.

- Trigger: emotion surprised, shocked; a sudden touch or loud sound.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 2800 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.surprised` | eye.pebble | `sx`, `sy`, `gy` |
| `brow.surprised` | brow.arc | `bl`, `ba` |
| `mouth.surprised` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gy | bl | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 90 | snap | 1160 | 1200 | -12 | 1 | 0.8 | 0 | 0.7 | 0.9 | 520 |
| 300 | settle | 1110 | 1140 | - | - | - | - | - | - | - |

Loop (period 2800 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gy | bl | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 1400 | hush | - | 1150 | - | - | - | - | - | - | - |
| 2800 | hush | - | 1140 | - | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gy` 0, `bl` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

A hard cut: 90 ms snap, the shortest blend in the set. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Pose spring overshoot exists (k 900, zeta 0.62, about 8 percent). The pop timing and the round mouth shape are new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 6 with 13 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 50 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

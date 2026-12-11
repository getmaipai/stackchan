# Twin Eyes: Love (heart eyes)

Card `love`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Special effect: each eye shows a heart that beats at 1.5 Hz; warm tint, blush on, a soft smile.

- Trigger: emotion love, reaction love.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 660 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.love` | eye.pebble | `sy`, `c` |
| `fxin.love` | fxin.* (inner effect part) | `gl`, `js` |
| `brow.love` | brow.arc | `bl`, `ba` |
| `cheek.love` | cheek.blush | `ck` |
| `mouth.love` | mouth.curve | `mb`, `mw` |

Special-effect eyes (inner effect part swap): `fxin.heart`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sy | c | gl | js | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 300 | settle | 970 | eye | heart | 1900 | 0.3 | 0.6 | 1 | 0.9 | 900 |

Loop (period 660 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sy | c | gl | js | bl | ba | ck | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - |
| 330 | hush | - | - | - | 2150 | - | - | - | - | - |
| 660 | hush | - | - | - | 1900 | - | - | - | - | - |

Defaults for any channel never set: `sy` 1000, `c` eye, `gl` none, `js` 1000, `bl` 0, `ba` 0.3, `ck` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 300 ms (settle). The inner effect swaps at the midpoint of the blend. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The live path draws a beating heart (`heart_beat` 1 + 0.14 sin^3, `MKM_PS_HEART`). It is a heart on Big eyes, not an inner effect part on a shared eye.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 11 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 42 bytes (estimate, not measured).
- Shapes in the worst frame: 6 of the live cap of 24 eye shapes (two eyes, two lid cuts, two inner effects). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

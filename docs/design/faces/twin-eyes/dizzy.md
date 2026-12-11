# Twin Eyes: Dizzy (spirals)

Card `dizzy`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Special effect: spirals turn in opposite directions inside the eyes; the eyes drift in small circles and wobble in height.

- Trigger: picked up and shaken, bumped in the accelerometer game.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 2000 ms.
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.dizzy` | eye.pebble | `sy`, `gx`, `gy`, `c` |
| `fxin.dizzy` | fxin.* (inner effect part) | `gl`, `js` |
| `brow.dizzy` | brow.arc | `bt` |
| `mouth.dizzy` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Special-effect eyes (inner effect part swap): `fxin.swirl`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sy | gx | gy | c | gl | js | bt | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 260 | glide | - | - | - | eye_cool | swirl | 2400 | -6 | -0.2 | 0.25 | 0.6 | 700 |

Loop (period 2000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sy | gx | gy | c | gl | js | bt | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 500 | hush | 1050 | 40 | -20 | - | - | - | - | - | - | - | - |
| 1000 | hush | 980 | 0 | -40 | - | - | - | - | - | - | - | - |
| 1500 | hush | 1050 | -40 | -20 | - | - | - | - | - | - | - | - |
| 2000 | hush | 980 | 0 | 0 | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `sy` 1000, `gx` 0, `gy` 0, `c` eye, `gl` none, `js` 1000, `bt` 0, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

In 260 ms (glide). The spin angle is a procedural overlay of the inner effect part, not a key. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No dizzy face in code. Needs the inner effect swap and a procedural spin.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 7 with 20 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 68 bytes (estimate, not measured).
- Shapes in the worst frame: 6 of the live cap of 24 eye shapes (two eyes, two lid cuts, two inner effects). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

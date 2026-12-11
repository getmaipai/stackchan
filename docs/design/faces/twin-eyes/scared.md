# Twin Eyes: Scared

Card `scared`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Narrow tall eyes, cool tint, brows high with the inner ends up, a trembling gaze, a sweat drop, a small wavering mouth.

- Trigger: a loud bang, being picked up fast, a fall.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 240 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.scared` | eye.pebble | `sx`, `sy`, `gx`, `gy`, `c` |
| `fxout.scared` | fxout.* (outer effect part) | `ek`, `ea` |
| `brow.scared` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.scared` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Outer effect parts (outside the eyes): `fxout.sweat`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gx | gy | c | ek | ea | bl | bt | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | 0 | - | - | - | - | - | - | - |
| 110 | snap | 900 | 1120 | - | -10 | eye_cool | sweat | 1 | 0.9 | -12 | 0.3 | -0.4 | 0.3 | 0.2 | 800 |

Loop (period 240 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gx | gy | c | ek | ea | bl | bt | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 60 | hush | - | - | 7 | - | - | - | - | - | - | - | - | - | - | - |
| 120 | hush | - | - | -7 | - | - | - | - | - | - | - | - | - | - | - |
| 180 | hush | - | - | 7 | - | - | - | - | - | - | - | - | - | - | - |
| 240 | hush | - | - | 0 | - | - | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gx` 0, `gy` 0, `c` eye, `ek` none, `ea` 1, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

In 110 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No scared face and no outer effect layer in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 7 with 18 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 64 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

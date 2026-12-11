# Twin Eyes: Crying (tear)

Card `crying`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Sad plus a tear that forms under the eye, falls and starts again; eyes squint a little; the mouth trembles.

- Trigger: emotion sad held for more than 20 s; a dropped game.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 700 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.crying` | eye.pebble | `sy`, `gy`, `c` |
| `lid.crying` | lid.upper + lid.lower | `o`, `la`, `lo` |
| `fxout.crying` | fxout.* (outer effect part) | `ek`, `ea` |
| `brow.crying` | brow.arc | `bl`, `bt`, `ba` |
| `mouth.crying` | mouth.curve | `mb`, `mo`, `mw` |

Outer effect parts (outside the eyes): `fxout.tear`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gy | la | lo | c | ek | ea | bl | bt | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | 0 | - | - | - | - | - | - |
| 420 | glide | 0.6 | 940 | 36 | -14 | 0.2 | eye_cool | tear | 1 | 0.5 | -14 | 0.1 | -0.8 | 0.3 | 800 |

Loop (period 700 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gy | la | lo | c | ek | ea | bl | bt | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 350 | hush | - | 930 | - | - | - | - | - | - | - | - | - | - | 0.15 | - |
| 700 | hush | - | 940 | - | - | - | - | - | - | - | - | - | - | 0.3 | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gy` 0, `la` 0, `lo` 0, `c` eye, `ek` none, `ea` 1, `bl` 0, `bt` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mw` 1000.

## Blend in

In 420 ms (glide); the tear starts when the eyes have settled. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No tear and no outer effect layer in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 19 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 58 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

# Twin Eyes: Star-struck

Card `starstruck`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Special effect: each eye holds a rounded star that pulses; outer sparkles twinkle; wide open smile.

- Trigger: a new person recognized, a gift, a game won.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 900 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.starstruck` | eye.pebble | `sx`, `sy`, `c` |
| `fxin.starstruck` | fxin.* (inner effect part) | `gl`, `js` |
| `fxout.starstruck` | fxout.* (outer effect part) | `ek`, `es` |
| `brow.starstruck` | brow.arc | `bl`, `ba` |
| `mouth.starstruck` | mouth.curve | `mb`, `mo`, `mw` |

Special-effect eyes (inner effect part swap): `fxin.star`.

Outer effect parts (outside the eyes): `fxout.sparkle`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | c | gl | js | ek | es | bl | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 200 | snap | 1100 | 1100 | eye_warm | star | 1500 | sparkle | 900 | 0.7 | 0.8 | 0.9 | 0.5 | 1000 |

Loop (period 900 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | c | gl | js | ek | es | bl | ba | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - | - |
| 450 | hush | - | - | - | - | 1720 | - | - | - | - | - | - | - |
| 900 | hush | - | - | - | - | 1500 | - | - | - | - | - | - | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `c` eye, `gl` none, `js` 1000, `ek` none, `es` 1000, `bl` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mw` 1000.

## Blend in

In 200 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**New: no existing code does this.**

No star eyes and no outer effect layer in code.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 14 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 6 of the live cap of 24 eye shapes (two eyes, two lid cuts, two inner effects). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

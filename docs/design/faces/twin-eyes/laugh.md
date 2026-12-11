# Twin Eyes: Laugh

Card `laugh`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Happy crescent plus a 2.5 Hz shake in height and a 2 px bounce; the mouth opens into a wide D.

- Trigger: emotion laughing, reaction laughing.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 400 ms.
- Overlays that run on top: `blink`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.laugh` | eye.pebble | `sx`, `sy`, `gy`, `c` |
| `lid.laugh` | lid.upper + lid.lower | `lo` |
| `brow.laugh` | brow.arc | `bl`, `ba` |
| `cheek.laugh` | cheek.blush | `ck` |
| `mouth.laugh` | mouth.curve | `mb`, `mo`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | sx | sy | gy | lo | c | bl | ba | ck | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 180 | snap | 1040 | 1000 | - | 0.92 | eye_warm | 0.5 | 0.7 | 1 | 1 | 0.8 | 1100 |

Loop (period 400 ms; the first row is the state the intro ended on):

| t (ms) | ease in | sx | sy | gy | lo | c | bl | ba | ck | mb | mo | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 100 | hush | - | 960 | -8 | - | - | - | - | - | - | 0.55 | - |
| 200 | hush | - | 1010 | 2 | - | - | - | - | - | - | 0.85 | - |
| 300 | hush | - | 960 | -8 | - | - | - | - | - | - | 0.55 | - |
| 400 | hush | - | 1010 | 2 | - | - | - | - | - | - | 0.85 | - |

Defaults for any channel never set: `sx` 1000, `sy` 1000, `gy` 0, `lo` 0, `c` eye, `bl` 0, `ba` 0.3, `ck` 0, `mb` 0.25, `mo` 0, `mw` 1000.

## Blend in

In 180 ms (snap). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The emotion table has laughing with a whole-picture bounce (`anim` bounce in `emotions-snapshot.json`); the live path has the shake as a pose. The per-eye shake curve is new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 7 with 22 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 72 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

# Twin Eyes: Low battery

Card `low_battery`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Lids half down, tint dims, gaze to the floor, one slow blink every 8 s. Cheaper than idle because nothing else moves.

- Trigger: battery low (host or unit power report).
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 8000 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.low_battery` | eye.pebble | `sy`, `gy`, `c` |
| `lid.low_battery` | lid.upper + lid.lower | `o` |
| `brow.low_battery` | brow.arc | `bl`, `bt` |
| `mouth.low_battery` | mouth.curve | `mb`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gy | c | bl | bt | mb | mw |
|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - |
| 900 | hush | 0.6 | 980 | 36 | eye_dim | -0.2 | -8 | -0.3 | 800 |

Loop (period 8000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gy | c | bl | bt | mb | mw |
|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - |
| 4000 | hush | - | 990 | - | - | - | - | - | - |
| 7200 | snap | 0 | - | - | - | - | - | - | - |
| 7350 | hush | - | - | - | - | - | - | - | - |
| 7700 | settle | 0.6 | - | - | - | - | - | - | - |
| 8000 | hush | - | 980 | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gy` 0, `c` eye, `bl` 0, `bt` 0, `mb` 0.25, `mw` 1000.

## Blend in

In 900 ms (hush), slow on purpose. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

The live path takes `lid_drop_pct` for tired at low battery (`mkm_live_in_t`). The dim tint token and the slow blink are new data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 8 with 12 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 56 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

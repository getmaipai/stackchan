# Twin Eyes: Snooze (bubble)

Card `snooze`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Closed arcs with a sleep bubble that grows and pops, again and again.

- Trigger: sleeping for more than 10 minutes.
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 5000 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.snooze` | eye.pebble | `sy`, `gy`, `c` |
| `lid.snooze` | lid.upper + lid.lower | `o` |
| `fxout.snooze` | fxout.* (outer effect part) | `ek`, `es`, `ea` |
| `brow.snooze` | brow.arc | `bl`, `ba` |
| `mouth.snooze` | mouth.curve | `mb`, `mw` |

Outer effect parts (outside the eyes): `fxout.bubble`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gy | c | ek | es | ea | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | 0 | - | - | - | - |
| 700 | hush | 0 | - | 20 | eye_dim | bubble | 1000 | 1 | 0 | 0.3 | 0.05 | 450 |

Loop (period 5000 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gy | c | ek | es | ea | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 2500 | hush | - | 1040 | - | - | - | - | - | - | - | - | - |
| 5000 | hush | - | 1000 | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gy` 0, `c` eye, `ek` none, `es` 1000, `ea` 1, `bl` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 700 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Partly supported by existing code (for Big eyes only); the rest is new.**

Snore puff and drool exist on the live path; a bubble part does not.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 13 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 46 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

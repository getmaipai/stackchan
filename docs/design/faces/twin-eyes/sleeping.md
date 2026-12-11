# Twin Eyes: Sleeping (floating z)

Card `sleeping`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

Lids shut as two soft arcs, dim tint, slow breathing; a z floats up and fades, three at a time.

- Trigger: emotion sleeping (9), closing (8).
- Type: hold (an intro that runs once, then a short loop that keeps the face alive until the state changes).
- Loop period: 4400 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.sleeping` | eye.pebble | `sy`, `gy`, `c` |
| `lid.sleeping` | lid.upper + lid.lower | `o` |
| `fxout.sleeping` | fxout.* (outer effect part) | `ek`, `es`, `ea` |
| `brow.sleeping` | brow.arc | `bl`, `ba` |
| `mouth.sleeping` | mouth.curve | `mb`, `mw` |

Outer effect parts (outside the eyes): `fxout.z`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sy | gy | c | ek | es | ea | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | 0 | - | - | - | - |
| 700 | hush | 0 | 1000 | 20 | eye_dim | z | 1000 | 1 | 0 | 0.3 | 0.1 | 500 |

Loop (period 4400 ms; the first row is the state the intro ended on):

| t (ms) | ease in | o | sy | gy | c | ek | es | ea | bl | ba | mb | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | - | - | - | - | - | - | - | - | - | - | - |
| 2200 | hush | - | 1040 | - | - | - | - | - | - | - | - | - |
| 4400 | hush | - | 1000 | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gy` 0, `c` eye, `ek` none, `es` 1000, `ea` 1, `bl` 0, `ba` 0.3, `mb` 0.25, `mw` 1000.

## Blend in

In 700 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Live path: `MKM_LID_SHUT`, snore puff and drool (`snore`, `drool_*` in `mkm_live_t`). The floating z is new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 5 with 14 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 48 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

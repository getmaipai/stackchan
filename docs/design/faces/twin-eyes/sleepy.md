# Twin Eyes: Sleepy (zz marks)

Card `sleepy`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

The nod-off loop: lids sink, rise with a jerk, sink again; small z marks beside the face; the mouth is a tiny flat line and yawns once per loop.

- Trigger: emotion sleepy (5), tired (7).
- Type: loop (runs until the state changes).
- Loop period: 5000 ms.
- Overlays that run on top: `breathe`.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.sleepy` | eye.pebble | `sy`, `gy`, `c` |
| `lid.sleepy` | lid.upper + lid.lower | `o` |
| `fxout.sleepy` | fxout.* (outer effect part) | `ek`, `es`, `ea` |
| `brow.sleepy` | brow.arc | `bl`, `ba` |
| `mouth.sleepy` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Outer effect parts (outside the eyes): `fxout.z`.

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Loop (period 5000 ms; the last row equals the first):

| t (ms) | ease in | o | sy | gy | c | ek | es | ea | bl | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | 0.55 | 980 | 24 | eye_dim | z | 700 | 0.75 | -0.3 | 0.1 | 0 | - | - | 500 |
| 1500 | hush | 0.3 | - | 34 | - | - | - | - | - | - | - | - | - | - |
| 1900 | snap | 0.7 | - | 18 | - | - | - | - | - | - | - | - | - | - |
| 2300 | hush | 0.5 | - | 26 | - | - | - | - | - | - | - | - | - | - |
| 3300 | hush | 0.25 | - | 36 | - | - | - | - | - | - | - | - | - | - |
| 3700 | hush | 0.3 | - | - | - | - | - | - | - | - | - | 0.8 | 0.7 | 650 |
| 4300 | hush | 0.5 | - | - | - | - | - | - | - | - | - | 0 | 0 | 500 |
| 5000 | hush | 0.55 | - | 24 | - | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sy` 1000, `gy` 0, `c` eye, `ek` none, `es` 1000, `ea` 1, `bl` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

In from awake over 500 ms (hush). The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Big eyes live path draws the nod (`MKM_LID_SLEEPY`, `maipai_kitmotion_core.h:374`; measured `layers_live` true on build 12524) and a yawn (`mkm_yawn_open`) in the tired state. The z marks are new.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 8 with 29 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 90 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

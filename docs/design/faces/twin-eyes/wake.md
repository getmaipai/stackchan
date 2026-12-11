# Twin Eyes: Wake

Card `wake`. Face: Twin Eyes (design). Part of [the Twin Eyes set](../README.md).

## Purpose and trigger

A waking stretch: one slow rise to half, a stretch (eyes widen, a small yawn), a blink, full open.

- Trigger: wake word while sleeping or sleepy; first screen after boot.
- Type: one-shot (runs once, hands back to the state under it).
- Overlays that run on top: none.

## Parts and presets

Always: `eye.pebble` (shared by every card), `lid.upper`, `lid.lower`. Optional parts follow the recipe (`brow.arc`, `cheek.blush`, `mouth.curve`) and are driven when present. Eyes are clean: no pupil, no iris, no glint.

| Preset | Drives part | Channels |
|---|---|---|
| `eye.wake` | eye.pebble | `sx`, `sy`, `gy`, `c` |
| `lid.wake` | lid.upper + lid.lower | `o` |
| `brow.wake` | brow.arc | `bl`, `ba` |
| `mouth.wake` | mouth.curve | `mb`, `mo`, `mr`, `mw` |

Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A channel that a key leaves out keeps its previous value (sticky). Values for one eye read `L: v` or `R: v`.

## Timeline

Intro (runs once):

| t (ms) | ease in | o | sx | sy | gy | c | bl | ba | mb | mo | mr | mw |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | glide | 0 | - | 1000 | - | eye_dim | -0.5 | 0 | 0.1 | - | - | 500 |
| 500 | hush | 0.35 | - | - | 26 | - | - | - | - | 0.7 | 0.7 | 650 |
| 900 | hush | 0.3 | - | - | - | - | - | - | - | - | - | - |
| 1100 | glide | 1 | 1050 | 1090 | -8 | eye | 0.3 | 0.4 | 0.25 | 0 | 0 | 1000 |
| 1350 | settle | - | 1000 | 1000 | 0 | - | 0 | 0.3 | - | - | - | - |
| 1500 | hush | - | - | - | - | - | - | - | - | - | - | - |
| 1580 | snap | 0 | - | - | - | - | - | - | - | - | - | - |
| 1700 | settle | 1 | - | - | - | - | - | - | - | - | - | - |

Defaults for any channel never set: `o` 1, `sx` 1000, `sy` 1000, `gy` 0, `c` eye, `bl` 0, `ba` 0.3, `mb` 0.25, `mo` 0, `mr` 0, `mw` 1000.

## Blend in

Starts from the shut pose; ends on idle values, so idle takes over with no blend. The player starts every preset from the values on screen now, never from rest, so an interrupted card never snaps.

## What the code supports today

**Already supported by existing code (for Big eyes only).**

Live path: the `wake` one-shot waking stretch (`mkm_lid_step`, `wake_stage`). Twin Eyes timing is data.

Whatever the row says, the animation is not stored as data for any recipe today: the pack holds still poses only. Running it for Twin Eyes needs the engine in [engine-needs.md](engine-needs.md).

## Size and CPU

- Keyframes: 8 with 31 channel values. Stored sparse (4 bytes per key, 2 per value) that is about 94 bytes (estimate, not measured).
- Shapes in the worst frame: 4 of the live cap of 24 eye shapes (two eyes, two lid cuts). Optional brows, cheeks and a mouth add 5, outer effects up to 3 more (prop cap 8).
- CPU: the player does 6 interpolations per tick; the drawing cost is the shapes above. Estimate, not measured; the live path already draws up to 24 shapes per refresh.

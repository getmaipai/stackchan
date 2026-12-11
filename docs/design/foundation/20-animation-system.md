# Animation system: one engine for the face and the screen

Placement: unit (layer 4, Face and screen: the engine only; the screen owner, covers and still face are layer 1 per decision 1 of [ARCHITECTURE](ARCHITECTURE.md)). Verdict: REBUILD the container (one engine over one screen owner), PORT the motion cores
(`maipai_kitmotion_core.h` SF229/SF238/SF245, `maipai_kitlayer` SF228a to d, overlay core TA03/O01 to O03, face cores F01 to F06).
Parents: [00-overview-and-phases.md](00-overview-and-phases.md), [10-movement-system.md](10-movement-system.md). Numbers: `kit-animation-spec.json`.

## Why

Face, overlays, captions, game screens, covers and the banner each run their own timer and draw from more than one task. Two crashes
(decision note) involve shared things: the screen bus lock from the idle task, and a flash cache check inside `kit_compose`. The kit
motion core is good and tested; what is missing is one owner of the screen and one way to say "animate this".

## Parts

| Part | What it is | Ported from |
|---|---|---|
| Screen owner (layer 1, Display and touch; the engine runs on its task) | the LVGL task (8 KB stack, FI04); the only task that calls `lv_*` or touches the screen bus | new rule over SF195, UX06 |
| Request queue | other tasks post `ScreenReq` (16 slots, newest per channel wins); never take the LVGL lock themselves | new |
| Clock | one 20 ms refresh tick; a part ticks at 33 ms only while busy (SF229); a still screen costs no tick | SF229, H02 |
| Easing set | linear, smoothstep, exponential follow (tau), exact spring (k, zeta, dt cap 50 ms), sin^n pulse | `maipai_kitmotion_core.h` |
| Track | one number (x, y, sx, sy, tilt, lid, alpha, open) chasing a target with one easing | kitmotion springs |
| Timeline | a fixed list of keyframes `{t_ms, track, value, easing}` played on the engine clock; loops or ends | new, replaces ad hoc timers (sleepy nod loop, yawn, snore, dots) |
| Layer | an LVGL object made once at boot, never per tick: bg, eye L, eye R, brow L, brow R, mouth, props | SF228b |
| Overlay layers | weather, event, front (PSRAM), with the adaptive governor | TA03, O01 to O03 |
| Text zone | captions and speech bubble, one zone at the bottom, off by default | F02, TA04, FI05 |
| System layer | banner strip, glyphs (mic, camera, remote, face seen), covers (update, adoption, lock; drawn by the layer 1 screen owner, the engine only pauses the face under them) | N01, FI01, NX05, TB05, UX04 |
| Kit face | data: recipe plus frame table plus emotion table becomes targets per part | SF190, SF197, SF241, `mk_frame_poses` |

## Channels, priorities and blending

Each layer's tracks are written by channels. The engine adds or overrides per channel, in this order (higher wins for overrides):

| Prio | Channel | Mode | Example |
|---|---|---|---|
| 1 | privacy and error | override, whole face | mute zipper, camera off, kit error frame (SF202, SF203) |
| 2 | cover | override, whole screen; the face pauses under it (UX06) | update, adoption, lock screen |
| 3 | game or page | override, whole screen | game player, swipe pages |
| 4 | reaction | override, timed (tap 0.4 s, pet 1.5 s) | surprised, happy |
| 5 | emotion | override, held | host emotion, dance faces (MD02) |
| 6 | turn state | override, held | listening, thinking dots (F05), speaking |
| 7 | mouth | add, on the mouth only | voice level or mouth cues (SF10, SF24, SF30) |
| 8 | gaze | add | host gaze, dance eyes (SF247, SF248) |
| 9 | idle life | add | drift, blink, breathing, idle jitter |

Overrides pick the target; adds stack on it (gaze plus drift plus breathing), clamped by the spec limits (9 px across, 8 px up and down,
3 px in 100 ms). A change of override target goes through the pose spring (k 900, zeta 0.62), so there is no pop. Overlays draw above the
face and below the system layer and stay out of the text zone and the eyes (O02).

## Head moves from animation

The engine never calls a servo. A timeline row with a head track sends `motion::request(Source::gesture, ...)` (emotion motion, nod,
shake) or `Source::dance` (dance faces ride the dance session) through the movement arbiter, and reads the verdict. A refused head move
leaves the face animation running. The head leads the eyes by 75 ms (spec): the engine delays the eye track, not the servo.

## Kit spec mapping

| Spec item (kit-animation-spec.md) | Engine part |
|---|---|
| Layers bg, eyes, brows, mouth, props | layers, built once by the part composer (SF228a) |
| Springs per part (k, zeta) | track easing `spring` with the JSON numbers |
| Drift, idle jitter, breathing | idle-life channel, add mode |
| Blink 55 ms down, 85 ms up, gap 2600 + rand mod 2600 | idle-life timeline, scheduler in the motion core |
| Lids, sleepy nod loop, closing, waking | turn-state and emotion timelines on the lid track |
| Speaking mouth from the voice level | mouth channel; level from playback or mouth cues |
| Thinking dots 1200 ms wave | turn-state timeline on props |
| Love beat, tired yawn, snore and drool | emotion timelines |
| Motion setting off, low, normal | engine gain on add channels; off lands every track on its target |
| Not done list (pupil, wink motion, color ease) | later rows of the same tables; no new code path |

## Memory and frame pacing

| Item | Budget | Proof |
|---|---|---|
| Internal RAM | at most 2 KB for objects and engine state; no object made or deleted while the face runs | `int_big` before and after, heap marks |
| PSRAM | sprites at most 400 KB per character (SF238 rule), overlays at most 256 KB | `psram_min` above 6 MB |
| Frame | 20 ms tick; at most 3 part moves per tick; a part move flushes only its old and new boxes | `self.face.bench_fps`, H01 |
| Full redraw | about 56 ms; only on a whole-screen override change | FACEFPS line |
| CPU while moving | 10 to 15 percent of a core | tick time log |
| Compose | runs on its own task with an internal stack; every flash write goes to the storage worker | no `cache_utils` assert in a 24 h soak |

Frame pacing rule: the engine computes every track on the true clock and caps a spring step at 50 ms, so a slow frame never throws a part.
When a tick overruns 20 ms twice in a row the governor (O03) drops overlay detail first, then idle life, never the turn state or privacy looks.

## Switches

| Switch | Default | Off means |
|---|---|---|
| `CONFIG_MAIPAI_L4_FACE` | y | no engine; the boot face is the still first frame (SF208) and the cues are the ring only |
| `CONFIG_MAIPAI_FACE_LAYERS` (new) | y | whole-frame kit face only, no parts move |
| `CONFIG_MAIPAI_FACE_FLUID` (H02) | y | tracks snap to targets |
| `CONFIG_MAIPAI_FX` (overlays and effects) | y | no overlay layers, no governor |
| `CONFIG_MAIPAI_FACE_CAPTIONS` | y, runtime off | no text zone |
| `CONFIG_MAIPAI_FACE_THINKING`, `_CLOCK`, `_TIMERS`, `_TOD` | y | that timeline and its glyphs are gone |
| Runtime: motion off, low, normal | normal | as in the spec |

Every switch passes `scripts/off-cost.sh`: compiled out and linked but off differ by under 1 KB of `internal_free` and `int_big`.

## Tests

Pure logic, on the host:

- Kept: `kitmotion_core_test.c`, `kitlayer_core_test.c`, `kitface_core_test.c`, `bigeye_core_test.c`, `overlay_core_test.c`,
  `face_cores_test.c`, `ui_motion_core_test.c`, `grid_anim_test.c`, the JSON to header drift test.
- New `anim_timeline_test.c`: keyframes at 1 ms and at 50 ms steps reach the same values; a loop wraps without a jump; an override with a
  higher priority wins and the lower one returns after it ends; adds clamp at the spec limits.
- New `screen_owner_check.sh`: fails when `lv_` calls or `LvglLockGuard` appear outside the screen folder and an allowlist that may only shrink.
- Golden frames from the virtual unit per state (neutral, listening, thinking, speaking level 3, muted, sleepy), regenerated and judged.

On the unit:

1. Bench FPS: idle face 0 refreshes a second when motion is off; under 15 percent of a core while talking.
2. Snapshot per state (FI03, FI06) matches the golden within the agreed pixel difference.
3. Head nod emotion while Listening: the face plays, the head stays (verdict `gated:listening`).
4. 24 hour soak with overlays on: no panic, `int_big` at least 24 KB, no tick over 40 ms more than once an hour.

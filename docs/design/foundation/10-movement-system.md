# Movement system: one door to the servos

Placement: unit (layer 3, Body). Verdict: REBUILD the ownership layer (the arbiter), PORT every rule under it (ML01, ML02, SF28, SF31, SF34, SF39, 038, L04/Y01, MD01, SF14, SF51, NX06, SF55).
Parent: [00-overview-and-phases.md](00-overview-and-phases.md). Numbers in tenths of a degree unless a row says degrees.

## Why

The limiter (ML01) already sits where every target passes (`Servo::update_angle_anim_target`). What is missing is an owner. Today 15 places call
`moveWithSpeed`, `lookAtNormalized`, `goHome` or `rotate` from four tasks, and each decides for itself (counted in the 526-patch tree):

| Writer today | File | Source name below |
|---|---|---|
| Host head tool `self.robot.set_head_angles` (with 038 cap, L04/Y01 gate) | `hal/hal_mcp.cpp` | user, host_look |
| Music stage 0 levels the head | `hal/hal_mcp.cpp` | dance |
| Keyframe dances (020) | `stackchan/animation/animation.cpp` | dance |
| Beat dance ladder (MD01), beat sway (V03) | `modifiers/beat_dance.h`, `beat_sway.h` | dance |
| Idle motion (037, off by default) | `modifiers/idle_motion.h` | idle |
| Speaking sway | `modifiers/speaking.h` | speak |
| Head pet reaction (047, 048, 056) | `modifiers/head_pet.h` | pet |
| Pickup reaction goes home | `modifiers/imu.h` | safe |
| Sleep look pitches to 0 (becomes 5 degrees, the safe floor) | `hal/board/stackchan_display.cc` | safe |
| Face seek and track (S10 to S14, FD04, SF55, NX06) | `hal/maipai_seek.cc` | seek |
| Bench probes | `hal/maipai_powerprobe.cc`, `maipai_bench.cc` | bench |

Two writers can hold the head in the same 20 ms step (idle and seek, speak and pet). The limiter scales both; nobody decides which one wins.

## The design

One arbiter in `firmware/src/motion/` owns the two `Servo` objects. It is the only code that calls `moveWithSpeed`,
`moveWithSpringParams`, `rotate`, `goHome` or `lookAt*`. Every source hands it a request; the arbiter's step runs inside the servo task
(SF31, every 20 ms, priority above the screen loop) and applies, in order:

1. **Gates** (below): may anything move now?
2. **Ownership**: which source holds the head?
3. **Source rules**: that source's angle box, speed cap and budget.
4. **Limiter** (ML01 core, unchanged): carried, orientation, USB, battery ladder scale the angle, speed and spring.
5. **Servo clock** (SF28): 400 degrees a second ceiling scaled by the limiter, real elapsed time, no jump at the end (SF34).
6. **Servo layer** (stock, unchanged): hard limits, wear counter, stall guard, the servo mutex (SF08).

## Sources, priority and ownership

| Prio | Source | Who asks | Box (yaw, pitch) | Speed cap | Budget |
|---|---|---|---|---|---|
| 0 | `safe` | arbiter itself: return to center, stop at angle, sleep pose, pickup home | any inside the safe range | 300 | none (exempt) |
| 1 | `user` | person asked: settings head pad, spoken "look left", remote with cue (TC01, FM03) | full | 1000 | 40 a minute (038) |
| 2 | `dance` | dance session (SF51), ladder steps (MD01), keyframe dance (020) | ladder pose table | ladder speed | 90 moves a minute (MD01), 10 min then 3 min rest (SF14) |
| 3 | `game` | game motion (G02) | +-300, 50..300 | 600 | 30 a minute |
| 4 | `seek` | turn to face (S14, FD04) | full | 600 | 4 turns a minute (NX06) |
| 5 | `pet` | head pet lean (056) | +-150 around now | 300 | 1 per touch |
| 6 | `gesture` | nod, shake, word reactions (U02), emotion motion | +-200 around now | 500 | 12 a minute |
| 7 | `speak` | speaking sway | +-50 around now | 200 | while speaking only |
| 8 | `idle` | idle motion, look-around, host idle look (L04) | +-800, 50..600 (stock, pitch floor raised from 0) | 300 | off by default (037) |

Rules:

- Units: yaw and pitch are tenths of a degree (`yaw10`, `pitch10`). The arbiter (MA01) has no pitch range: the servo layer owns it, and the device's home is yaw 0, pitch 0 (checked on the robot 2026-11-23; idle uses pitch 0 to 600). `full` means yaw -1280 to 1280 and the servo layer's own pitch range. The angle boxes in the table that name a pitch floor of 50 are targets for later limiter work, not what the code enforces today.
- A request names its source and a `hold_ms` (how long it wants the head, at most 60 s; dance sessions renew every second).
- A higher priority takes the head at once; the old owner gets `preempted` and must ask again. A lower priority is refused with `busy` and counted.
- When an owner releases (or its `hold_ms` runs out) the arbiter sends `safe` center after 300 ms, unless another source took the head first.
- Same priority: the newer request wins (a dance step replaces the last step).
- `speak` and `idle` never take the head from anyone; they fill gaps only.
- `safe` moves are exempt from ownership, budgets and every gate except the carried and side or inverted bands (a held robot never moves).

## State gates

Checked every step, before ownership. A gate that closes stops a move under way at the current angle (today only quiet and the limiter hold do this; ML02 only refuses new targets).

| Gate | Read from | Effect |
|---|---|---|
| Listening (mic open) | the turn state hub (layer 2 owner, Turn state in [70](70-voice-wake-and-listening.md); until then `Application::GetDeviceState`) | hold all; nothing exempt. Servo noise reaches the mic. |
| Open turn (wake to first reply audio, and the whole reply when talk-over echo canceling is on) | turn state hub | hold all; requests queue (newest per source) and run when it closes |
| Speaking, mic closed | turn state hub | only `user`, `dance` (already running), `gesture`, `speak` |
| Carried, side, inverted | ML01 | hold all, `safe` included |
| Battery hold band, minimal band | ML01 | hold all but `safe`; dances refused (dance_max 0) |
| Current or heat high (stall guard trip, or 3 trips in 60 s) | servo layer | hold all but `safe` for 5 min; status `servo_rest` |
| Brownout seen at boot (reset reason) | boot reason | `user` and `safe` only for the first 60 s and until a battery reading arrives |
| Lock on (LK01) | lock core | refuse `user` from the host and remote; local touch sources stay |
| Full quiet (106) | privacy core | hold all, `safe` included |
| Hard mute (mic off) | privacy core | no gate (moving makes no sound worth hiding) |
| Night (quiet hours) | sound policy | `idle` and `seek` idle watch refused; others at 50 percent speed |

## Data shapes and interface

Pure logic in `motion/marb_core.h` (plain C99, no clock of its own, a host test compiles it). Device side in `motion/motion_door.{h,cc}`.

```c
typedef enum { MS_SAFE, MS_USER, MS_DANCE, MS_GAME, MS_SEEK, MS_PET, MS_GESTURE, MS_SPEAK, MS_IDLE, MS_COUNT } marb_src_t;
typedef enum { MV_MOVED, MV_SCALED, MV_HELD, MV_BUSY, MV_BUDGET, MV_GATED, MV_BAD } marb_verdict_t;
typedef struct { uint8_t src; int16_t yaw, pitch; uint16_t speed; uint16_t hold_ms; uint8_t relative; } marb_req_t;
typedef struct { uint32_t gates; /* bit per gate */ uint8_t owner; uint32_t owner_since, owner_until;
                 uint16_t used[MS_COUNT]; uint32_t window_at[MS_COUNT]; uint32_t refused[MS_COUNT]; uint8_t last_why[MS_COUNT]; } marb_t;
marb_verdict_t marb_offer(marb_t*, const marb_req_t*, uint32_t now_ms);  /* decides; does not move */
int  marb_step(marb_t*, uint32_t now_ms, uint32_t gates, marb_req_t* out); /* 1 when *out must be sent this step */
void marb_release(marb_t*, uint8_t src, uint32_t now_ms);
```

```cpp
namespace motion {
Verdict request(Source src, int yaw10, int pitch10, int speed, uint16_t hold_ms, bool relative = false); // any task, no lock held
void release(Source src);
void step(uint32_t now_ms);           // servo task only; the one place that writes the Servo objects
Status status();                      // copy for tools and logs
}
```

Requests from other tasks go through an 8-slot queue (one slot per source, newest wins), so no caller takes the LVGL lock or the servo mutex.
Modifiers (idle, speak, pet, beat dance) call `motion::request` instead of `stackchan.motion()`. RAM: the state is about 120 bytes static, no task, no heap.

## Status and logging

- `self.motion.status` keeps every ML01 field and adds `owner`, `owner_age_ms`, `gates` (names), and per source `refused` and `last_why`.
- One log line when the owner or a gate changes, at most one per second: `motion: owner dance -> safe (released)`, `motion: gate listening on`.
- The minute memory report gets `motion_refused` and `servo_rest`. The host reads the status after every head command it sends and logs the verdict word.

## Failure modes

| Failure | Detect | Do |
|---|---|---|
| Servo stall | stock stall guard, current over limit for 300 ms | torque stays, target becomes current angle, `servo_rest` 5 min after 3 trips in 60 s |
| Brownout under motion | reset reason at boot | boot gate above; a second brownout within 10 min turns `dance`, `game` and `idle` off until the next charge |
| Servo bus read fails | 3 failed reads in a row | hold, status `bus_error`, retry once a minute |
| IMU silent | ML01 stale reading after 2 s | orientation unknown: 50 percent (ML01) |
| Servo task stuck | task watchdog (SF49 supervisor) | restart guard of layer 1 |
| Caller floods requests | queue keeps one per source | no growth; `refused` counts |

## Why the voice dance did not move the head (2026-11-23 09:38)

The host log shows `head command dance`, then the turn ended, then `dance ladder: step 1 ... step 4 ... step 0`, and no head motion. From the code:

1. The host chose its own ladder, not the unit's dance session. `dance_wiring.request_show` uses the session only when the hello features
   contain `dance_session`; no patch adds that word to the hello features (the only match is an esp_timer name in SF51).
2. The ladder sends `self.music.stage N`. The unit answers `{"ok":false,"error":"the music features are off..."}` when the music switch is
   off (MD01, `maipai_music.cc`). The log shows `music features off` at 01:43 and 10:17. No `tool failed` line appears at 09:38, so the
   calls returned; `DanceLadder._enter` only catches exceptions and never reads `ok`. Every step was refused while the host logged it.
3. Even with music on: on USB the limiter caps the ladder at step 3 (no full dance); a follow-up Listening refuses every target (ML02);
   and the host head gate refused the final level with `must be still (charging)`.

What makes it reliable here: one dance implementation on the unit (SF51 session plus the MD01 ladder) under the `dance` source. The host
sends `self.robot.dance {name}` and gets a verdict word (`moved`, `gated:listening`, `budget`, `carried`), never a silent `ok:false`.
The session starts only once the turn gate is open, so the host no longer has to time it. The end of a dance is a `safe` center that no
host gate can refuse. Phase 0 host fixes: read `ok` on every stage call and fall back to `self.robot.dance`; detect the session by tool list.

## Tests

Pure logic (host, no robot), each runs through a pytest wrapper like `host/tests/test_stackchan_motion_limit.py`:

- `marb_core_test.c` (new): the priority table; preempt and `busy`; release sends center after 300 ms; every gate row above; `safe` exempt
  except carried and inverted; budgets per source over a simulated hour; the queue keeps one per source; gate closing stops a move.
- Kept as they are: `motion_limit_core_test.c`, `servo_clock_core_test.c`, `dance_ladder_test.c`, `dance_cap_core_test.c`,
  `dance_synth_test.c`, `headgate_core_test.c`, `seek_core_test.c`, `pickup_core_test.c`, `face_track_core_test.c`.
- Host: `test_dance_ladder_refused.py` (new): an `ok:false` stage ends the dance with a reason and tries `self.robot.dance`.
- Script: `scripts/servo-door-check.sh` fails when `moveWithSpeed|moveWithSpringParams|lookAt|goHome|->rotate(` appears outside
  `firmware/src/motion/` and the stock servo files. Runs in `scripts/check.sh`.

On the unit (bench image, dev OTA):

1. `self.motion.force carried 1`, then a head command: verdict `gated:carried`, head still, `refused` rises.
2. Say the wake word, send a head command while Listening: `gated:listening`; after the turn, the same command moves (peak_dps above 0).
3. Spoken "dance" with music off and on: `owner dance` within 2 s of the turn ending, `peak_dps` above 0, center at the end.
4. `self.bench.servo_rate`: median step 20 ms, p95 under 25 ms, servo task stack margin at least 1,500 bytes.
5. 24 hour soak with idle motion on: `servo_rest` 0, no panic.

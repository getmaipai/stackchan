# How it works: Dance and music

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `dance`. Systems: `dance`. Status: partial. Checked against the code of 2026-11-25.

A dance starts three ways. A spoken "dance" or the hub's Dance button makes the host call `self.dance.session` with `start_stage` 2. The `self.robot.dance` tool, the screen's Dance button and a word reaction call the unit directly and start at step 1. The unit then runs a ladder once a second: eyes, nod, sway, full, then back down, on a steady beat it makes itself. Each head move goes through the motion door as source `dance`. The limiter caps the top step. A touch, the stop tool, a spoken stop or the end of the timer finishes it. The music routine is the same ladder, but the beat is measured from the room and the routine is off until `self.music.set` turns it on. Dance faces: see face-and-animation.md.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Start: tool, word reaction, screen button, spoken ask, hub command. A tool or reaction start is step 1. A spoken or hub start is step 2 (`HEAD_START_STAGE = 2`). | `dance.routine` | `fw:main/hal/hal_mcp.cpp` (`maipai_dance_play`, `self.robot.dance`), `fw:main/hal/maipai_react.cc:138`, `host/maipai_body/bodies/stackchan/dance_wiring.py` (`request_show`, `spoken_dance`, `command`), `host/maipai_body/bodies/stackchan/dance.py` (`is_dance_request`) | shipped | none read-only: `self.robot.dance` changes state. Read the `self.logs.read` line `dance session: N BPM, N s, from step 2 up to step 4` (tag `MaipaiDance`). |
| Session and ladder: `self.dance.session` (name or bpm, seconds 10 to 120, `max_stage`, `start_stage`). A 1 s timer steps the ladder: eyes (1), nod (2), sway (3), full (4), hold the peak, then down through every step to 0. Tempo: happy 90, robot 120, panic 140, look_around 80. | `dance.session`, `dance.beat` | `fw:main/hal/maipai_dance_session.cc:138` (start), `:208` (tool), `fw:main/hal/maipai_dance_ladder_core.h:90` (`mdl_start_at`), `:372` (`mdl_synth_bpm_for`) | shipped | `self.logs.read` lines `dance session: ...` and `dance session over` (tag `MaipaiDance`). |
| Head ramp and nod range (DS01, DS02). The head swing starts at 65 percent and reaches 100 percent at the ninth move. The pitch servo reaches only 30 to 870 tenths of a degree, so nod targets are 50 and 200, sway holds 100. At most 90 head moves a minute. | `dance.beat` | `fw:main/hal/maipai_dance_ladder_core.h:213` (pitch rest 50), `:258` (`mdl_head_ramp_pct`), `:268` (`mdl_ramp_pitch`), `:283` (budget), `fw:main/stackchan/modifiers/beat_dance.h:95`, `fw:main/hal/hal_servo.cpp:384` (pitch limit) | shipped | `self.motion.status` field `peak_dps.pitch` above 0 after a dance (it was 0 before DS02). |
| Music routine and beat source. With a song, the unit measures the beat (`maipai_beat_get`, confidence 30 or more, fresh within 3 s). With a hand-chosen dance, the session sets a synthetic beat (`maipai_beat_synth_set`). With Home reachable the host judges the music; with the link down the unit judges (SF166: always strict). Off at boot until `self.music.set` is on. | `dance.beat`, `dance.host_music` | `fw:main/hal/maipai_music.cc:433-460` (beat), `:173-300` (offline ladder), `:541` (`self.music.set`), `fw:main/hal/maipai_beat.h`, `host/maipai_body/bodies/stackchan/music_dance.py`, `host/maipai_body/bodies/stackchan/music_dance_wiring.py` | partial (off by default) | `self.music.get_status` is not on the lab host list. Read the `self.logs.read` line `offline music: nod` (tag `MAIPAI-MUSIC`). |
| Limiter on dances. `maipai_motion_dances_ok` refuses a start when `dance_max` is 0. `maipai_music_stage_set` lowers the step to `dance_max`. Muted or full quiet refuses the step (the unit stays still). Offline dancing rests 3 minutes after 10 minutes of motion (SF14). | `motion.limiter`, `dance.beat` | `fw:main/hal/maipai_dance_session.cc:142`, `fw:main/hal/hal_mcp.cpp` (`maipai_music_stage_set`), `fw:main/hal/maipai_dance_cap_core.h:14-16` | shipped | `self.motion.status` field `dance_max` (0 to 4). |
| Stop on the unit. `self.robot.stop_dance` ends the session, the beat dance and any keyframe dance. DS03: one firm strip sample (reading 2 or more) or a finger on the glass ends a dance, runs from a one-shot timer, then queues the event `head_touch` with `dance_stop` 1. A weak reading never stops it. Two stops need 500 ms between them. | `dance.routine` | `fw:main/hal/hal_mcp.cpp` (`self.robot.stop_dance`, `maipai_dance_touch_stop`), `fw:main/hal/maipai_dance_touch_core.h`, `fw:main/hal/hal_head_touch.cpp:166`, `fw:main/hal/maipai_screen.cc:102` | shipped | `self.logs.read` line `a touch (strip) ends the dance` or `(glass)` (tag `MaipaiDance`). `self.robot.stop_dance` changes state. |
| Stop from the host. A whole-utterance stop phrase ("stop", "stop dancing", "that's enough") ends every running dance and calls `self.robot.stop_dance`. A touch event that the phantom filter lets through (`strong`, `tap`, a held contact, or a burst) ends it after a 1 s start grace. The `dance_stop` flag from DS03 skips the grace. The runner also ends on a turn, wake word, shake, tilt, camera cue, low battery, offline, emergency stop or `limited`. | `dance.routine` | `host/maipai_body/bodies/stackchan/stop_phrases.py`, `host/maipai_body/bodies/stackchan/turn.py:1635-1655`, `host/maipai_body/bodies/stackchan/dance.py:355-379` (`on_events`), `:427-455` (`_interrupt`), `host/maipai_body/bodies/stackchan/head_touch_filter.py`, `host/maipai_body/app.py:1949`, `:1980` | shipped | host log line `the spoken stop ended a dance`; none on the unit (the host half only). |
| Host half: `DanceRunner` (gates, ring frames, stop), `UnitSessionPlan` (asks for the unit's session, falls back to a host ladder or the little dance), phrase cycle for the music dance, music controller. | `dance.routine`, `dance.host_music` | `host/maipai_body/bodies/stackchan/dance.py`, `dance_wiring.py`, `dance_ladder.py`, `dance_phrases.py`, `music_dance.py`, `music_dance_wiring.py`, `motion_limit.py` | shipped | none on the unit: host log lines `StackChan dance: the unit started ...`. |
| Dance faces | none here | see face-and-animation.md | see that page | see that page |

## Known gaps

- Keyframe dances (`happy`, `robot`, `panic`, `look_around` when no session starts, plus the extras) move the head with no source tag, so they never own the head. Evidence: `fw:main/stackchan/animation/animation.cpp:28`, no `MP_MOVE_AS` in `fw:main/stackchan/modifiers/dance.h`.
- `BeatSwayModifier` is still included in `fw:main/hal/hal_mcp.cpp:62` but nothing builds it. The pitch edits DS02 made in `fw:main/stackchan/modifiers/beat_sway.h` do not run.
- A running session does not end when the robot is lifted. `maipai_dance_session_start` checks the limiter once, and the door then holds the head. Only the host (`_interrupt`, `limited`) or the timer ends it. Evidence: `fw:main/hal/maipai_dance_session.cc:142`, `:78-130`.
- A spoken stop and the host's tap rules need the host. On the unit alone only a firm touch, `self.robot.stop_dance` or the timer ends a dance. Evidence: `host/maipai_body/bodies/stackchan/stop_phrases.py`.
- `self.robot.dance` and word reactions start at step 1 (the eyes), not the nod. Evidence: `fw:main/hal/hal_mcp.cpp` (`maipai_dance_session_start(name, 0, 45, 4)`).

## Unproven

- UNPROVEN: this page was checked before DS04 landed (2026-11-25). DS04 lets a tap or a shake end a dance when the head strip reads weak. Deciding check: read `firmware/patches/DS04-dance-stops-on-weak-touch-and-shake.patch` and update the stop rows above.
- UNPROVEN: after DS02 the nod moves the head on the bench build 12524. Deciding check: start `self.dance.session` with `start_stage` 2, then read `self.motion.status` and require `peak_dps.pitch` above 0.
- UNPROVEN: a firm strip touch ends a dance on build 12524. Deciding check: during a dance, touch the head strip, then `self.logs.read` for `a touch (strip) ends the dance`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.motion.status`: `dance_max`

## From the code

Everything below is read from the code on each run.

Unit tools (8): `self.dance.session`, `self.face.gaze`, `self.music.get_status`, `self.music.set`, `self.music.stage`, `self.robot.dance`, `self.robot.dance_list`, `self.robot.stop_dance`.

Build switches its patches add (2): `CONFIG_MAIPAI_DANCE_EXTRAS`, `CONFIG_MAIPAI_MUSIC_DANCE`.

Firmware files its patches touch (26; the number is how many patches): `firmware/main/hal/hal_mcp.cpp` (7), `firmware/main/hal/maipai_music.cc` (6), `firmware/main/hal/maipai_dance_ladder_core.h` (4), `firmware/main/hal/maipai_dance_session.h` (4), `firmware/main/stackchan/modifiers/beat_dance.h` (4), `firmware/main/Kconfig.projbuild` (2), `firmware/main/hal/hal_head_touch.cpp` (2), `firmware/main/hal/maipai_dance_session.cc` (2), `firmware/main/hal/maipai_music_judge.h` (2), `firmware/main/stackchan/modifiers/beat_sway.h` (2), `firmware/main/hal/maipai_beat.h` (1), `firmware/main/hal/maipai_dance_cap_core.h` (1), `firmware/main/hal/maipai_dance_touch_core.h` (1), `firmware/main/hal/maipai_dance_touch_rules.h` (1), `firmware/main/hal/maipai_dances_core.h` (1), `firmware/main/hal/maipai_decor.cc` (1), `firmware/main/hal/maipai_decor.h` (1), `firmware/main/hal/maipai_decor_core.h` (1), `firmware/main/hal/maipai_fx.cc` (1), `firmware/main/hal/maipai_fx.h` (1) and 6 more.

## Patches

14 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `020` | 020-dance-mcp-tools | hal_mcp.cpp |
| patch `V03` | V03-music-dance | Kconfig.projbuild, hal_mcp.cpp, maipai_beat.h, maipai_music.cc and 6 more |
| patch `V04` | V04-dance-extras | Kconfig.projbuild, hal_mcp.cpp, maipai_dances_core.h |
| patch `MF01` | MF01-music-feature-task-stack-6144 | maipai_music.cc |
| patch `MD01` | MD01-music-dance-ladder-and-beat-dance | hal_mcp.cpp, maipai_dance_ladder_core.h, maipai_music.cc, beat_dance.h |
| patch `MD03` | MD03-music-notes-and-eye-gaze-tools | maipai_decor.cc, maipai_decor.h, maipai_decor_core.h |
| patch `SF14` | SF14-offline-dance-rest-cap | maipai_dance_cap_core.h, maipai_music.cc |
| patch `SF51` | SF51-dance-session-on-a-synthetic-beat | hal_mcp.cpp, maipai_dance_ladder_core.h, maipai_dance_session.cc, maipai_dance_session.h and 4 more |
| patch `SF166` | SF166-strict-music-judge | maipai_music.cc, maipai_music_judge.h |
| patch `SF227` | SF227-react-dance-count | maipai_react_core.h |
| patch `DS01` | DS01-dance-start-stage-and-head-ramp | maipai_dance_ladder_core.h, maipai_dance_session.cc, maipai_dance_session.h, beat_dance.h |
| patch `DS02` | DS02-nod-inside-pitch-range | maipai_dance_ladder_core.h, beat_dance.h, beat_sway.h |
| patch `DS03` | DS03-touch-ends-a-dance | hal_head_touch.cpp, hal_mcp.cpp, maipai_dance_session.h, maipai_dance_touch_core.h and 1 more |
| patch `DS04` | DS04-dance-stops-on-weak-touch-and-shake | hal_head_touch.cpp, hal_mcp.cpp, maipai_dance_session.h, maipai_dance_touch_rules.h |

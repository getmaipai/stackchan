# 70 Voice: wake word and listening

Placement: unit firmware layer 2 (voice) for the wake engine, the listen state machine and the mic gates; the host for end of speech, the noise gate and the answer. Verdict: PORT the logic; REBUILD two seams so every wake setting sits behind one switch and one function.

Ported patches: 030 (wake model from assets), L01 (no echo canceller on the second mic), L03 (8 s follow-up), L09 (stop word model not loaded), 049 (stop word code, model off), 068 (state guard), SF03 and SF12 (listen guard follows voice, `listen_ended`), 107 (mic guards), T03 (wake cue and self-test), TB01 (listening cues), SF18 and SF29 (barge decisions, talk over with the speaker loopback, off by default), ML02 (no movement while listening), WD01 (`wake_seen`). L05 is out (see below).
Seams in the stock tree: the audio engine's setup calls `mp_wake_config(afe_config)` (one function sets input format, echo canceller, trigger mode); the application's wake handler calls `mp_voice_on_wake(word)`; every state change calls `mp_turn_state_set(state)` (the one turn state owner of the decision).

## Wake engine settings

| Setting | 2026-11-15 image (old base, backup `~/stackchan-backups/2026-11-15`) | Today | Switch (new) |
|---|---|---|---|
| Echo canceller | on, fed by the second mic (wrong reference) | on, input format `MR` (L01R, 11-25; L01 off was undone) | none: always on |
| Trigger mode | 90 | 95 from L05 (11-16); L05 taken off ORDER on 11-23, not yet built | `CONFIG_MAIPAI_WAKE_DET_MODE` (90 or 95) |
| Follow-up listen | 20 s | 8 s (L03) | `CONFIG_MAIPAI_FOLLOWUP_S` |
| Listen guard | fixed | 8 s after the last voice, 60 s cap (SF03) | none |
| Stop word model | probed at boot | not loaded (L09: 11 to 14 KB internal RAM) | `CONFIG_MAIPAI_STOP_WORD` (n) |
| Talk over (speaker loopback, format `MR`) | absent | built, off (SF29) | `CONFIG_MAIPAI_TALK_OVER_AEC` (n) |
| Head still while listening | no | ML02 | none |
| Host noise gate, medium | (host) | min voiced 0.4 s, staged to 0.25 s on 11-23 | host setting `noise_level` |
| Host end-of-speech wait | (host) | `quick` 0.5 s default, staged to `normal` 0.9 s on 11-23 | host setting `wait_after_talking` |

## Missed wake words: front end against stock (2026-11-25, static diff plus lab log, nothing flashed)

Owner report: the wake phrase needs about three tries; the unit logs `wake_seen` for every detection, so a miss means the detector never fired. Diff of `afe_audio_engine.cc` and the codec against the pinned stock tree:

| Part | Stock | Ours | Same? |
|---|---|---|---|
| Echo canceller, input format | `MR`, `aec_init` on, enabled while the wake word is armed | same since L01R (11-25) | yes |
| Noise suppression, AGC | off, off | off, off | yes |
| Voice detector | `VAD_MODE_0`, 100 ms | same | yes |
| Wake model and mode | WakeNet, `DET_MODE_90` | same (L05 is off ORDER) | yes |
| Mic gain | 60 dB asked on channel 0 (the codec clamps it) | same; the second slot keeps the chip default | yes |
| Stop word model | probed at boot | not loaded (L09) | no, not a detector input |
| Speaker while idle | silent | silent | yes |

Asleep hypothesis: not supported. The asleep stage only dims the screen and changes the face (`routines.py`); it touches neither the microphone nor the wake engine. Of the five detections in the lab log (2026-11-24 and 25), two came from the awake stage and three at the moment the unit left asleep; `wake_selftest` reads alive every minute (fed 150, fetched 47). Level after a wake is healthy (uplink peak 0.28 to 0.73, rms 0.02 to 0.05), so the mic is not deaf or clipped.

Verdict: L01 is the one candidate left (the factory build ran the canceller). It cannot be reverted blind: L01 was made because the canceller fed MIC2 deafened the unit after hours. Unproven; the L01 numbers were injected clean clips, never a real voice at 1 m. Decide with the bench plan below: run the `aec` kind (SF29, real speaker loopback reference) against the plain kind with a real voice at 1 m and 3 m, 20 tries each, count `wake_seen`. No patch queued.

### Finding and hard rule (owner, 2026-11-25): the echo canceller stays on

Real voice at 1 m on build 12522 (echo canceller on, input format `MR`, patch L01R): 3 of 3 wakes on the first try (lab log 11:13:42, 11:13:51, 11:14:00). With L01 (canceller off, format `MN`) the owner needed about three tries. Injected phrases from the `say` command (0 of 20 on 12522, 0 of 6 before) say nothing about a real voice and are not a measure.

Hard rule: **echo cancellation is never turned off again.** Patch L01R (`L01R-wake-aec-always-on.patch`, after L01 in ORDER) turns it on in every build kind, with no switch. L01 stays in ORDER only so the later patches still apply. Deafness after hours, the reason for L01, is fixed some other way (a better reference channel, a reset of the canceller on a schedule, or a self-test that re-arms it), never by disabling the canceller. `host/tests/test_wake_aec_always_on.py` fails if L01R leaves ORDER or moves before L01, gains a switch, or any later patch sets `aec_init` false or the unused-channel format `N`. The soak on build 12522 (`.runs/soak-summary-12522.txt`, started 11:02, judged at 3 hours, 14:02, by owner decision 2026-11-25 instead of 12) is the deafness check; the unit is not flashed again before it ends. Table above: the "Ours" column for the canceller now reads on, `MR`.

The exact front end settings inside the 11-15 image cannot be read from the dump without its ELF, so the bench measures it as a whole. Each switch is changed alone; the bench picks the value. Evidence for the host changes: 7 utterances dropped as "only 0.22 to 0.32 s of voiced sound (needs 0.4)" while the transcript had 5 to 8 characters.

## The listen state machine

States: `idle`, `listening`, `thinking`, `speaking`. Mute, full quiet and the lock are gates, not states: they refuse entry to `listening` (107, LK03) and `wake_seen` says why.

| Opens a listen | Message to the host |
|---|---|
| Wake word | `listen detect` |
| Tap on the face | `listen start` |
| Follow-up after a reply (the unit reopens by itself) | `listen start` |
| Host tool `self.audio.listen` | `listen start` |

| Ends a listen | Owner | Value |
|---|---|---|
| End of speech (the person stopped) | host | wait 0.5, 0.9 or 1.3 s (`WAIT_S`) after the last voiced frame |
| Nothing said in a follow-up | host | 3.5 s (`FOLLOW_UP_S`) |
| No voice | unit guard (SF03) | 8 s after entry or after the last voice |
| Hard cap | unit guard | 60 s after entry |
| No audio reached the host (new) | unit | 1.0 s with zero frames sent |
| Touch, stop word, mute, abort | unit | at once |

Order rule: the host's timers end a listen before the unit's guard does (3.5 s and 0.9 s against 8 s), so the guard is a safety net, never the normal ending. A test pins this order.
**Endpointing lives on the host.** It has the speech model and the person's wait setting. The unit's voice detector drives only the light and the guard. The unit sends `listen stop` only from the guard, the cap or an abort, each with `listen_ended` and its reason.
**Turn id (new).** Every listen message carries a `turn_id` (a counter since boot). The host ignores a second `listen start` with the same id. Evidence: 537 turns in the lab log ended with 0 audio frames, 531 of them within 0.1 s; most sit between two starts that arrived back to back.

## Mic gating around cues and playback

- **Hard mute** reads nothing from the mic (107); the wake engine is not fed.
- **Wake cue.** The tone plays from a sample loaded before any network step (TB01), under 150 ms after the phrase. Today the host drops the first 0.3 s of every listen blind (`POPUP_HOLD_S`, unmeasured). New: the unit marks the frames that overlap its own cue (`cue: true` in the frame header), and the host drops exactly those.
- **While speaking** without talk over, the host drops uplink frames, then ignores the mic for 0.9 s after playback (`ECHO_COOLDOWN_S`).
- **Movement.** Servo noise reaches the mic, so the head holds still while listening (ML02).

## Pre-roll (new)

Wake to first uplink frame is 135 ms today, and the host drops 0.3 s more. A question said in one breath ("Hi Stack Chan, what time is it") can lose its first word. The unit keeps the last 600 ms of encoded frames in a PSRAM ring (about 1.5 KB of 60 ms frames) and sends the frames after the wake phrase's end first, marked `preroll: true`. Off costs nothing: `CONFIG_MAIPAI_PREROLL` (n) compiles the ring out.

## The silent listen after a reply

Seen 2026-11-23 09:38:38: after a dance reply the unit opened a follow-up listen, the ring showed listening, and the host got 0 frames for 3.5 s, then said "no speech". Two causes are possible: a duplicate start (fixed by the turn id), or the unit's mic path not reopened after playback. The second is not proven. The check that decides it: the new `listen_ended why=no_audio` event carries the audio service flags (input on, voice processing on, codec input on). When the unit has sent no frame 1.0 s into a listen, it ends the listen itself and sends that event, so the host never waits 3.5 s on silence that is the unit's fault.

## Barge-in and the stop word

- **Touch** stops a reply at once (target under 200 ms to silence).
- **Wake word while speaking** (SF18): the first hit is ignored (`wake_seen why=barge_first_hit`); a second within 1 s interrupts. A sentence marked `no_barge` is never interrupted, nor for 500 ms after it. Late frames of the stopped reply are dropped until the next `tts start`.
- **Spoken "stop"** works only when the mic hears over the speaker: with talk over on (SF29, speaker loopback) the host's stop check gets frames while speaking. The on-robot stop word model stays off until it fits 6 KB of internal RAM.

## Measurement plan

Tool: `scripts/fw-voice-bench.py` on a `bench` image (V01 and L06 trace points, `self.bench.inject` plays recorded clips into the mic path at real pace). It needs the cable and today resets the robot through it, which risks the stuck boot (see 40). New: `--no-reset` (a software restart through the tool) and a link mode that injects through the lab host and reads the `LAT` lines from the dev log ring. Acoustic runs add a speaker 1 m and 3 m from the robot playing the same clips.
Runs, same clips, same day: (A) today's image; (B) each switch of the table alone; (C) the 2026-11-15 image (cable, owner present). Every run 20 rounds plus a 10 minute idle noise run (`--noise`).

| Measure | Pass |
|---|---|
| Wake hit, injected at 100, 60, 35 percent level | at least 19 of 20 each, and not below (C) |
| Wake hit, acoustic at 1 m and 3 m | at least 18 of 20 and 16 of 20 |
| False wakes | 0 in the 10 min noise run; at most 1 per 8 h in the soak (count `wake_seen`) |
| Phrase end to cue sound queued | p95 under 150 ms |
| Wake to first uplink frame | p95 under 150 ms |
| First word kept (one-breath question) | 9 of 10 transcripts hold it (with pre-roll) |
| Listens with 0 frames | 0 per 100 turns |
| Spoken utterance of 3 words or more dropped by the noise gate | 0 per 100 turns |
| Replies to its own reply tail | 0 in 20 turns |
| Touch to silence | under 200 ms |
| Memory with the chosen settings | memory gate floors (see 60) |

Results go to `.runs/voice-bench-<build>.md`; the chosen value of each switch is written in this file with its run.

## Lane units (each 1 to 6 files with a test that fails first)

| Unit | Files | Failing test first |
|---|---|---|
| U70-1 host ignores a duplicate start | `host/maipai_body/bodies/stackchan/turn.py` | `host/tests/test_listen_turn_id.py`: two starts with one `turn_id` make one turn |
| U70-2 host ends on `no_audio` at once | `turn.py` | test: `listen_ended why=no_audio` ends the turn with that reason, not `no_speech` after 3.5 s |
| U70-3 cue frames dropped by mark | `turn.py` | test: frames marked `cue` are dropped, unmarked frames in the first 0.3 s are kept |
| U70-4 wake config in one function | `maipai_wake_config_core.h` | `wake_config_core_test.c`: each switch value gives the expected format, canceller and trigger mode |
| U70-5 listen core: no audio, turn id, pre-roll order | `maipai_listen_guard_core.h` | `listen_guard_core_test.c`: 1.0 s with 0 frames ends with `no_audio`; pre-roll frames go first |
| U70-6 the wake switches exist | `Kconfig.projbuild` of layer 2, `sdkconfig.core.defaults` | `host/tests/test_wake_switches.py`: the switches of the table and `CONFIG_MAIPAI_PREROLL` exist with their defaults; also pins that every host timer is shorter than the unit guard |
| U70-7 bench without a reset | `scripts/fw-voice-bench.py` | `host/tests/test_voice_bench_args.py`: `--no-reset` never toggles the serial reset lines |

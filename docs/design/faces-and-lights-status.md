# Faces and lights: what the plan says and what is built

Audit of the owner's 44-condition plan ("StackChan Faces and Lights", the approved artifact) against `main` at the time of writing. Later owner decisions override the plan's own columns: the shared palette (`light-palette.md`: listening green, speaking cyan, thinking white, getting data violet, face seen yellow, camera pink, blue only for security, red only for the AI-down dot and the disconnected Wi-Fi icon), the icons row (`hearing-speaking-icons.md`), and amber as the one "look at the screen" color. Where the plan says "ring off" for listening, thinking or speaking, the built ring follows the shared standard instead (marked RR below).

Last flashed image: build 12532 (`firmware-memory.md`). It holds the patch `ORDER` up to Z04. Queued for the next flash: PB01 (privacy boot) and the heap-poisoning config change; neither is a face or light condition. Per-patch flash membership between builds 12526 and 12532 is inferred from `ORDER` and commit times, not from a flash record.

## Counts

| Status | Rows | Count |
|---|---|---|
| shipped (running on the unit, or unit and host both done) | 1 to 8, 10 to 17, 20 to 29, 34, 35, 40, 43, 44 | 31 |
| queued for flash | none (the queued patches touch no condition) | 0 |
| host only (host code and tests, no unit half or unit half unproven) | 9, 18, 19, 33, 36, 42 | 6 |
| missing or unverified | 30, 31, 32, 37, 38, 39, 41 | 7 |

Many shipped rows are partial: the face and ring are done but a new earcon or the new face is missing. The Gaps column says which.

## The 44 conditions

Paths: host files are under `host/maipai_body/` (`B` = `bodies/stackchan/`), tests under `host/tests/`, patches under `firmware/patches/`. Pytest is `host/.venv/bin/python -m pytest -q <file>`.

| # | Condition | Plan (face / ring / sound) | Built | Status | Gaps | Proof |
|---|---|---|---|---|---|---|
| 1 | Boot, joining Wi-Fi | link screen, bars cycle / off / none | unit: R03 link screen, C02 boot screen and boot ring, UX36 | shipped | ring: C02 still lights the boot ring (RR) | `grep -m1 Intent firmware/patches/R03-link-looks.patch` |
| 2 | Wi-Fi setup needed | slashed bars, setup text / cyan pulse 0.6 / needs-you earcon, wake line | host: `indicator/looks.py` PAIRING; unit: R03, UX38 setup lights, V02 "no Wi-Fi" clip | shipped | needs_you earcon has no audio (earcon 1) | `grep -n PAIRING maipai_bot_host/indicator/looks.py` |
| 3 | Connecting to Home | boot screen or corner strip / off / "still connecting" | unit: R03 strip, V02 "connecting" clip; host: `test_stackchan_light_wiring.py` | shipped | ring is dim amber after 45 s, not off (RR) | `grep -m1 Intent firmware/patches/V02-offline-phrases.patch` |
| 4 | Pairing needed or refused | key screen / cyan pulse 0.6 / needs-you once, day | host: PAIRING row, `B/sounds.py`; unit: R03 part 3 (`ws_refused`), V02 "refused" clip | shipped | needs_you earcon missing | `grep -n ws_refused firmware/patches/R03-link-looks.patch` |
| 5 | Ready, connected | neutral / off / success chime day | base `success` sound; `test_indicator_looks.py` idle dark | shipped | call site on first hello unverified | `grep -n success host/maipai_body/bodies/stackchan/sounds.py` |
| 6 | Idle, awake | neutral, blink, drift / off | kitface idle; looks IDLE weight 0 | shipped | none | `host/.venv/bin/python -m pytest -q host/tests/test_indicator_looks.py -k idle` |
| 7 | Drowsy | sleepy / off | `expression/rest.py` (120 s, 60 s at night), UI06 | shipped | `routines.py` SLEEP_ANIMATION_ENABLED is off | `grep -n drowsy host/maipai_body/expression/rest.py` |
| 8 | Asleep | sleeping, level 5 / off | rest.py 300 s (150 s night), C05, UI06; ring dark when asleep | shipped | screen level is 35, not 5 (changed 2026-11-17) | `grep -n sleep_brightness host/maipai_body/bodies/stackchan/routines.py` |
| 9 | Night | night palette / off / lines skipped | host: `is_night_now`, `presence/night.py`, `NIGHT_OK` in sounds.py, dark_room | host only | on-unit night palette patch id not found | `host/.venv/bin/python -m pytest -q host/tests/test_night.py` |
| 10 | Waking up | wake blink / off | rest.py wake; W01; test waking shows no glow | shipped | none | `grep -n test_waking host/tests/test_stackchan_light_service.py` |
| 11 | Wake word or tap | NEW listening face / blue steady / pop | host: `expression_map.py` sends `listening`; looks LISTENING green (RR, blue in plan); unit: TB01, HS05, T03 pop | shipped | the new listening face is being built on the tall-eyes engine (other helper); until then neutral plus perk | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_listening_thinking_faces.py` |
| 12 | Hearing you | listening stays / green >= 0.5 | looks LIVE (floor 0.5, ignores night); HS01 and HS02 microphone icon | shipped | none | `grep -n LIVE_FLOOR maipai_bot_host/indicator/looks.py` |
| 13 | Thinking | NEW thinking face / off | host: THINKING white steady (RR), brain icon push; unit: F05 doubt pose plus dots, HS05 brain icon | shipped | new thinking face by the other helper | `grep -n THINKING maipai_bot_host/indicator/looks.py` |
| 14 | Speaking | mood face + mouth / off / reply | `face_vocabulary.py`, SPEAKING cyan (RR), HS01 speaker icon, mouth follows level | shipped | none | `grep -n SPEAKING maipai_bot_host/indicator/looks.py` |
| 15 | Turn over | neutral / off | funnel back to idle; `test_stackchan_listening_thinking_faces.py` | shipped | none | same file as row 11, `-k neutral` |
| 16 | Head command | face stays / off / ack | `B/head_commands.py`, `head_gate.py`; acks now come from variant pools (`reply_variants.py`) | shipped | none | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_head_commands.py` |
| 17 | Looking for a face | head sweeps / off | `B/head_search.py`; unit seeker `maipai_seek.cc` | shipped | none | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_head_search.py` |
| 18 | Face found | no change / off | host: looks FACE_SEEN yellow double blink, `B/face_seen.py`; unit: FD01 to FD04, HS04 yellow icon | host only | ring row is yellow, plan says off (RR). The host now raises it (`light_service.cue_face_seen`, 3 s hold, wired in `app.py` from the frame look path); unit-side flash of HS04 yellow icon is in 12532 by inference | `host/.venv/bin/python -m pytest -q host/tests/test_faces_lights_host.py -k face` |
| 19 | Camera picture | face stays / pink flashes then steady / shutter click | host: CAMERA row, `B/sounds.py` asks for `shutter`; unit: HS02, HS03 icon flash, T05 | host only | shutter has no audio on the unit (earcon 6) | `grep -n shutter host/maipai_body/bodies/stackchan/sounds.py` |
| 20 | Local looking | nothing / off | HS02: own looks leave the camera icon gray | shipped | none | `grep -n "own looks" docs/design/hearing-speaking-icons.md` |
| 21 | Petted | happy + heart / off | `B/reactions.py`, 056, M01 | shipped | none | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_reactions.py` |
| 22 | Tapped | happy a moment / off | `head_touch_filter.py`, 047 | shipped | face on tap unverified | `grep -n "^def test" host/tests/test_stackchan_head_tap_replay.py` |
| 23 | Shaken | surprised + dizzy / off / line | `reactions.py`, C04 | shipped | none | `grep -n shake host/maipai_body/bodies/stackchan/reactions.py` |
| 24 | Tilted | doubt / off / line | `B/orientation.py`, I01, SF103 | shipped | face mapping unverified | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_orientation.py` |
| 25 | Upside down | surprised / off / line | same as 24 | shipped | face mapping unverified | same |
| 26 | Face down | sleepy / off / line | same as 24 | shipped | face mapping unverified | same |
| 27 | Picked up | as shake or tilt / off | `maipai_pickup.cc` events lifted, carried, set_down; `presence/carry_reaction.py` | shipped | built beyond the plan | `host/.venv/bin/python -m pytest -q host/tests/test_pickup_events_host.py` |
| 28 | Put down upright | neutral, sensors ignored 30 s | `motion_state.py`, `set_down` event | shipped | 30 s ignore unverified | `host/.venv/bin/python -m pytest -q host/tests/test_motion_state_carry.py` |
| 29 | Low battery | tired + glyph / amber pulse 0.3 / falling earcon then line | host: ATTENTION row, `B/sounds.py` low-battery line; unit: T01, T06 (amber at 20, pulsing at 10), base `low_battery` sound | shipped | unit thresholds 20 and 10, host 15 | `grep -m1 Intent firmware/patches/T06-low-battery-words-level-and-light.patch` |
| 30 | Charging starts | glyph / off / plug-in earcon | unit: T06 green while charging at 20 or less (RR); 115 charger event rules | missing | plug_in earcon has no audio and no call site (earcon 2) | `grep -n MS_PWR_PLUG firmware/patches/115-sounds-core.patch` |
| 31 | Fully charged | none / off / charged earcon | 115 logic only | missing | earcon 3 and its call site | `grep -rn charged host/maipai_body/bodies/stackchan/sounds.py` |
| 32 | Unplugged | glyph / off / unplug earcon | 115 `MS_PWR_UNPLUG` logic only | missing | earcon 4 and its call site | `grep -n MS_PWR_UNPLUG firmware/patches/115-sounds-core.patch` |
| 33 | Home unreachable | muted face, "Offline" strip / amber pulse / offline earcon | host: ATTENTION on offline after 10 s (`light_wiring.py`); unit: R03 strip, T04 vibration tone after 3 min | host only | muted palette deliberately not taken in R03; 10 s earcon missing (earcon 5) | `grep -n "NOT taken" firmware/patches/R03-link-looks.patch` |
| 34 | Offline tap or wake | doubt + "Can't reach Home" / 5 body lines, 4 clips | host: `speech/offline_clips.json` (5 unreachable variants), `test_offline_clips*.py`; unit: V02, K12 | shipped | body-up lines never played on a unit; the clip voice license check is marked not done (`speech/clip_voice.json`), it comes before they ship | `ls host/tests \| grep offline` |
| 35 | Back online | palette back / off / chime, "I'm back" after 1 min | host: `link/rung0.py`, `run_loop.py` now say a varied "back_online" line; unit: R03, T04, V02, 115 `back_clip` | shipped | none | `host/.venv/bin/python -m pytest -q host/tests/test_link_rung0.py` |
| 36 | Error or fault | sorry + line / amber pulse / error earcon then line | host: `fault` fact (`app.py`), `B/error_line.py`, sounds.py; base `exclamation` | host only | unit has no error face fed by the host | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_error_line.py` |
| 37 | Updating firmware | update screen / white fast pulse / chime + "updated" | unit: update cover (percent, refused, installed); UX38 has UPDATE rows nothing calls | missing | ring half; post-reboot line | `grep -n UPDATE_PROGRESS firmware/patches/UX38-setup-lights.patch` |
| 38 | Screen sleep | screen off / ring blanked | stock sleep callback changes nothing on screen | missing | unverified: unit check needed (power-and-boot page) | `grep -n "sleep callback" docs/design/foundation/how-it-works/battery-and-charging.md` |
| 39 | Power button | sleeping / blank before cut / goodbye | sounds.py lists `goodbye`; 115 has the id | missing | power-key interrupt and goodbye earcon (earcon 7, brief 8) | `grep -n GOODBYE firmware/patches/115-sounds-core.patch` |
| 40 | Idle shutdown | screen off / ring blanked | `stackchan.cc` power off at 600 s while discharging, no hub socket | shipped | ring state at cut unverified | `grep -n "Idle power" docs/design/foundation/how-it-works/battery-and-charging.md` |
| 41 | Off, on USB | screen off / ring dark | none | missing | unit check decides which part powers the ring | none yet (needs the unit) |
| 42 | Self-test | face stays / test colors / each earcon | host: `B/sounds.py` `sound_test`, `test_light_probe.py` | host only | seven of the earcons answer "missing" | `grep -n "def test_the_self_test" host/tests/test_stackchan_sounds.py` |
| 43 | DANCE light show | dance faces / rainbow, beat pulse / "Let's dance" | host: `dance.py`, `dance_wiring.py`, `dance_phrases.py` (varied via `reply_variants`), DANCE magenta row; unit: 020, V03, V04, MD01, MD02, DS01 to DS03 | shipped | rainbow sweep and beat tempo not found (two-color frames); Settings button and three-tap start unverified | `host/.venv/bin/python -m pytest -q host/tests/test_stackchan_dance.py` |
| 44 | Dance ends | neutral / ring normal | `dance.py`, DS03, DS04, `test_dance_touch_stop.py` | shipped | tap-to-stop on the real robot not yet proven | `host/.venv/bin/python -m pytest -q host/tests/test_dance_touch_stop.py` |

## Raised by the host now (brain icon and ring)

These were in the unit and the standard but nothing in the host raised them. Tests: `host/tests/test_faces_lights_host.py`.

| State | Raised when | Icon | Ring | Code |
|---|---|---|---|---|
| getting data | a package handler (notes, Home Assistant) or the memory lookup runs for a turn | brain violet, orbiting dot | violet breathing (`getting_data` row) | `brain_state_push.data_scope`, `maipai_bot_host/brain/own_llm.py` |
| AI down | the model call fails with a refused or lost connection, a timeout, or HTTP 502, 503, 504 (own LLM and Home turn client) | brain crossed out | the one amber row, dark at night; red is never on the ring | `brain_state_push.ai_failed`, `maipai_bot_host/brain/own_llm.py`, `maipai_bot_host/brain/home.py`, `light_service.follow_brain` |
| face seen | the host detector finds a face in a frame (every frame, not rate limited) | face yellow (already) | yellow double blink, 3 s hold, only while idle and by day | `face_seen.FaceSeenSignal(on_seen=...)`, `light_service.cue_face_seen`, `app.py` |

Down holds 60 s after the last failed call, or until a turn gets an answer (`ai_ok`); the turn's own idle events do not wipe it. Thinking, speaking and listening ring rows already followed the turn funnel.

Spoken lines from variant pools (`reply_variants.py`): `ai_down` (4 lines, said when the AI is unreachable, replacing the fixed sentence in `own_llm.py` and the `model_failed` path in `turn.py`) and `back_online` (4 lines, replacing the fixed fallback in `run_loop.py` and `link/rung0.py`). Pre-rendered clips (offline unreachable, 5 variants) were already varied. Low-battery, pairing and offline lines that carry numbers or a rendered clip stay as they are: a pool entry for a clip needs the clip rendered in the one clip voice (`speech/clip_voice.json`, `scripts/render-voice-clips.sh`).

## Unit-side briefs (not built here)

None of these fit a small patch today: the earcons need audio assets and a new play path in the image, the rest need a unit check or touch the tall-eyes files another helper owns. Memory rule for every item: the largest free internal block stays at or above 24,576 B, and the patch reports its size delta; earcons are PCM or OGG assets in flash (app image, about 120 KB for all seven per the plan, against 1.3 MB free), never RAM tables.

1. needs_you earcon (rows 2, 4). Two notes rising, once, day only (also at night for Wi-Fi setup). Add the asset beside the five shipped sounds, register it in `maipai_sounds.cc` (116), add the id to the policy table in `maipai_sounds_core.h` (115). Test: `host/tests/firmware/sounds_core_test.c` plays the id; unit check: `self.audio.play_sound {name:"needs_you"}` no longer answers missing.
2. plug_in earcon (row 30). Two notes rising, day only. Call site: the charger edge in the 2 s battery read (`ms_power_event_t`, 115); needs the call, the asset and a test of the edge rule.
3. charged earcon (row 31). Three notes rising, once, day only. Same edge source as 2 (full flag).
4. unplug earcon (row 32). One note falling, day only. Same edge source.
5. offline earcon (row 33). Two notes falling, once, day only, 10 s after the host link drops (T04 plays the vibration tone after 3 minutes today; the timer in T04 moves to 10 s for the earcon only).
6. shutter click (row 19). Short click, also at night, played with the HS03 lens flash; the host already asks for it (`sounds.py`, rate limit 2 s, 500 a day).
7. goodbye earcon (row 39). Three notes falling, also at night, played before the cut.
8. power-key blanking (rows 38, 39, 41). Needs a unit check first: does the power key reboot or power off, which part powers the ring on USB. Then a power-key interrupt that blanks the ring and plays goodbye before the cut. Do not start before the check.
9. update ring (row 37). Call the existing `UX38` rows (`UPDATE_PROGRESS`, `UPDATE_DONE`, `UPDATE_FAILED`) from the update cover; white fast pulse only when the update runs device side. Small, but it touches the update screen, so it ships with the next flash train.
10. listening and thinking faces (rows 11, 13). Owned by the helper on the tall-eyes engine; not touched here.
11. muted offline look (row 33). The plan wants muted palette and lowered eyes; R03 chose not to. Needs an owner decision before work.

The seven earcons are also what the Settings self-test (row 42) needs: until they exist it reports seven missing sounds.

## Built since (patches EC01 to EC03)

Briefs 1 to 7 (the seven earcons and their triggers), 8 (power key goodbye and blanking, flag register unproven on the unit), 9 (update ring) and 11 (offline look data; the drawing hook is left for the tall-eyes helper) are built and not yet flashed. Details, sizes and the brief for the hook: `docs/design/earcons-and-power-key.md`.

# StackChan against the other bot, ability by ability

StackChan matches 21 of the other bot's 29 agent abilities today, each with code on the real path and a test. Five are partly built, two are not built, and one needs a measurement before it can be called possible. Checked from code on 2026-12-23; nothing here was seen on a robot unless a row says so.

"Built" means the code is wired into the app and a test names it. Paths are from the repo root; `bs/` stands for `host/maipai_body/bodies/stackchan/`, and tests sit in `host/tests/`.

## Built

| Ability | Code | Test |
|---|---|---|
| Wake word | `firmware/patches/L01R-wake-aec-always-on.patch`, `bs/turn.py` | `test_wake_aec_always_on.py` |
| Look to wake | `bs/stare_wake_unit.py` on the shared `presence/stare_wake_runner.py`; the unit opens the microphone (`firmware/patches/LW01-host-opens-the-microphone.patch`). Off until Home turns on `robot.wake.stare`; not yet judged with a person in front of the unit | `test_stackchan_stare_wake.py` |
| Home voice with talk-over | `bs/barge.py` | `test_barge_marks.py` |
| Announce | `bs/announce.py` | `test_stackchan_announce.py` |
| Offline lines | `bs/turn.py` (shared `offline_clips`) | `test_offline_clips_wiring.py` |
| Home lines | `bs/home_lines.py` | `test_stackchan_home_lines.py` |
| Motion limits and conditions | `bs/motion_limit.py` | `test_stackchan_motion_limit.py` |
| Hand gestures | `bs/hand_watch.py` | `test_stackchan_hand_gestures.py` |
| Held or fallen handling | `bs/orientation.py` | `test_stackchan_handling.py` |
| Home command channel | `host/maipai_body/app.py` (`CommandChannel`) | `test_stackchan_v025.py` |
| Home body cues | `bs/home_cue_moves.py` | `test_stackchan_home_cues.py` |
| Pairing | `bs/xiaozhi/pairing.py`, shared `PairingStore` | `test_stackchan_dashboard_pairing.py` |
| State report and pulse | `host/maipai_body/link/state_frame.py`, `link/pulse_seams.py` | `test_stackchan_state_frame.py`, `test_stackchan_pulse.py` |
| Room survey | `bs/room_survey_run.py` | `test_stackchan_room_survey.py` |
| Offline time, timer, volume, stop | `bs/turn.py`, `bs/volume.py`, `bs/stop_phrases.py`, `bs/alarm_commands.py` | `test_stackchan_clock_commands.py` |
| Television words to Home | `bs/follow_reactions.py` | `test_stackchan_follow_reactions.py` |
| Spoken low battery | `bs/sounds.py` | `test_stackchan_sounds.py` |
| Owner volume by voice | `bs/volume.py`, `bs/owner_levels.py` | `test_stackchan_volume.py` |
| Shared look | `bs/shared_look_glance.py` | `test_stackchan_shared_look.py` |
| Thinking clock | `bs/turn.py` (shared `turn_clock`) | `test_reply_streaming.py` |
| Power panel | `bs/power_source.py` | `test_stackchan_power_source.py` |

## Partly built

| Ability | What exists | What is missing | Needs |
|---|---|---|---|
| Hub discovery | `discover_hub` in `host/maipai_body/app.py`, `test_app_link_ladder.py` | Nothing, by design: the installed host uses the address it was given and never searches unasked (`test_no_unasked_hub.py`) | Nothing |
| Smile back | `bs/smile_back.py`, shared gate `presence/smile_reflex.py`, `test_stackchan_smile_back.py` | An expression model. Neither bot has one, so the gate never fires | The owner's choice of a model and its license, then a pinned download in commons |
| Idle glances | Idle head motion in the unit (`bs/power_idle.py` sets it on and off) | A glance toward where a person last was; that logic sits only in the other bot's agent code | Commons first, then a host seam |
| Face keeps the head over a voice from elsewhere | A fresh face gets one turn and no pan (`test_stackchan_wake_look.py`) | The hold rule itself, which sits only in the other bot's agent code; and StackChan has no voice bearing to hold against | Commons first; only useful with a voice bearing (see below) |
| Link watchdog | `bs/xiaozhi/watchdog.py` reboots a unit that is connected but silent (`test_stackchan_device_watchdog.py`) | A check of the router and the hub with a plain report. Wi-Fi recovery is the unit's own roaming (patches RM01, RM02) | Host work only |

## Not built

| Ability | Why | Needs |
|---|---|---|
| Natural move shape | The host sends one head target and a speed; the eased shape sits only in the other bot's agent code. The unit allows about 40 head calls a minute, so shaping belongs in the unit | Commons first, then likely a firmware patch |
| Motor fault rule | The shared `presence/motor_health.py` is wired only for the other bot. StackChan's servos report no fault to the host; the unit has its own stall guard (patch ML01) | A unit reading first; maybe not possible with these servos |

## Not known to be possible

| Ability | Why |
|---|---|
| Wake voice direction | `get_doa()` answers nothing. The unit's audio front end takes one microphone and one echo reference, so there may be no second microphone signal to compare. A bench measurement (`test_measure_wake_doa.py` is the tool) decides whether this is a build or a hardware limit |

## What waits on a person

Loaded on the unit on 2026-12-23 (firmware build 13524): a conversation counts as care (MC01), the unit falls asleep by itself (SL01), sound reasons and the "full" tone once per stay on the cable (SR01), the microphone tool for look to wake (LW01). Still to check on the unit: a spoken turn counted as care, and a real held look.

Needs the unit paired with Home: everything Home sends or reads. That is Home lines, announce, body cues, the command channel, the room survey, television words, hand gestures and shared look (both off until Home turns them on), the state report and pulse, and Home's mood rule.

Needs the owner's decision: the expression model for smile back.

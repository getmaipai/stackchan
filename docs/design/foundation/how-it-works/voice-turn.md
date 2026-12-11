# How it works: Voice turn pipeline

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `voice-turn`. Systems: `speech`, `turn`. Status: partial. Checked against the code of 2026-11-25.

A turn starts when the unit sends `listen detect` (wake word) or `listen start` (tap, or the follow-up after a reply). The host opens a capture, decodes the Opus frames to 16 kHz and runs speech to text. A noise gate drops what is not a person. The host then picks an answer. Fixed local commands (stop, lock, alarm, brightness, volume, head, and others) are answered on the host with no model. Everything else goes to the unit's own model or to Home. The reply is cut into sentences. Each sentence becomes speech, Opus frames at 24 kHz, and is sent as `tts start`, `sentence_start`, frames, `tts stop`. The unit owns the turn state. The host keeps a copy.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Voice socket and listen messages: hello, `listen` (`start`, `detect`, `stop`), `abort`, `mcp`; binary frames go to the turn bridge. The unit builds the listen JSON with `turn_id` and `cue_ms` | `turn.bridge` | `host/maipai_body/bodies/stackchan/xiaozhi/server.py:925`, `:970`, `:982`, `fw:xiaozhi-esp32/main/protocols/protocol.cc:77`, `host/maipai_body/app.py:2663` | shipped | `self.logs.read` line `Wake word detected: <word> (state: N)` (tag `Application`) for a wake start; the host log line `StackChan voice: listen detect (mode auto) for session ...` |
| Capture and speech to text: Opus decoded and resampled to 16 kHz; Home mode uses the hub's streaming recognizer, local mode uses the local engine with end-of-speech wait `quick` 0.5 s, `normal` 0.9 s, `patient` 1.3 s. The noise gate (medium: 0.25 s minimum voiced) drops short or quiet audio | `turn.bridge` | `host/maipai_body/bodies/stackchan/turn.py:101`, `:969`, `:1166`, `:1393`, `commons/bot-host/src/maipai_bot_host/speech/local_speech.py:70`, `commons/bot-host/src/maipai_bot_host/speech/noise_gate.py:32`, `commons/bot-host/src/maipai_bot_host/speech/stt_stream.py:41` | shipped | none on the unit (host only). Host log lines `StackChan voice: speech-to-text ended (final, N characters)` and `dropped an utterance (<reason>)` |
| Local commands without the brain, tried in this order after speech to text: stop phrase, repeat, lock word, alarm or timer, brightness, volume, language coach, talk game, head and dance, gaze question, sight question. A stop phrase or lock word ends the turn with no spoken answer | `turn.bridge` | `host/maipai_body/bodies/stackchan/turn.py:1630`, `:1459`, `host/maipai_body/bodies/stackchan/stop_phrases.py:14`, `host/tests/test_stackchan_stop_phrases.py` | shipped | none on the unit (host only). Host log line `StackChan voice: stop check ... -> yes`, or `volume command`, `head command`, `alarm command` |
| Brain choice: Home adapter or own LLM. The model follows the unit (`has_own_llm`: the unit has its own model URL, or no Home and a top-level model URL). Speech to text and text to speech follow the host config (`LocalBackend` when the brain is not Home and a model URL is set) | `turn.bridge` | `host/maipai_body/units.py:150`, `:176`, `host/maipai_body/config.py:212`, `commons/bot-host/src/maipai_bot_host/brain/home.py:12`, `commons/bot-host/src/maipai_bot_host/brain/own_llm.py:105`, `host/maipai_body/bodies/stackchan/speech_backend.py:32`, `host/maipai_body/bodies/stackchan/turn.py:1376` | shipped | none on the unit (host only): the host unit snapshot field `own_llm` (`units.py:203`) |
| Reply to speech: the reply streams as whole sentences, mood tags are stripped, each sentence is synthesized, encoded as Opus (24 kHz, 60 ms, voice mode) and paced to the unit with `tts start`, `tts sentence_start` (caption text, `no_barge` when the sentence says the wake phrase), frames, `tts stop` | `speech.host_voice`, `speech.host_reply_stream`, `speech.captions` | `host/maipai_body/bodies/stackchan/turn.py:1937`, `:2060`, `:227`, `:302`, `host/maipai_body/bodies/stackchan/xiaozhi/server.py:1557`, `commons/bot-host/src/maipai_bot_host/speech/reply_stream.py`, `host/maipai_body/bodies/stackchan/barge.py:37` | shipped | `self.logs.read` lines `<< <sentence>` (tag `Application`, `fw:xiaozhi-esp32/main/application.cc:822`) |
| Playback on the unit: `tts start` sets Speaking; frames go to a decode queue of 20 frames (1.2 s) and a frame that arrives to a full queue is dropped; `tts stop` returns to Listening and sends `listen start` (the follow-up); the speaker follows volume and the sound policy | `speech.player`, `speech.volume`, `speech.policy` | `fw:xiaozhi-esp32/main/application.cc:781`, `:794`, `fw:xiaozhi-esp32/main/audio/audio_service.h:43`, `fw:xiaozhi-esp32/main/audio/audio_service.cc:733`, `fw:main/hal/maipai_sounds.cc:599` | shipped | `self.audio.sound_info` (policy, play counts, `volume_now`) and `self.logs.read` lines `<< <sentence>` |
| Turn states and who owns them: the unit's device state is the one truth (`idle`, `listening`, `speaking`, plus `connecting`, `notifying`). The host keeps `_states` per session with only `idle`, `listening`, `speaking`. There is no `thinking` state on either side: the face and ring show thinking from a host cue while the unit stays in `listening`. The planned single `turn_state` owner (`mp_turn_state_set`) is not in the tree | `turn.state` | `fw:xiaozhi-esp32/main/device_state.h:5`, `fw:xiaozhi-esp32/main/application.cc:363`, `host/maipai_body/bodies/stackchan/turn.py:1094`, `:1665`, `:2108`, `fw:main/hal/maipai_face.cc:208` | partial | `wake_seen` event fields `state` and `state_name` (`fw:xiaozhi-esp32/main/application.cc:1122`); log line `State guard returning listening to idle after N seconds` |
| Follow-up listen without the wake word: after `tts stop` the unit reopens listening by itself; the host marks a `listen start` within 2.0 s of a turn's end as a follow-up (`FOLLOW_UP_AFTER_S`), gives it 3.5 s (`FOLLOW_UP_S`) and refuses one within 4.0 s of a line the robot said on its own (`REACTION_LISTEN_S`) | `turn.follow_up` | `host/maipai_body/bodies/stackchan/turn.py:64`, `:68`, `:73`, `:1076`, `:1086`, `fw:xiaozhi-esp32/main/application.cc:805`, `host/tests/test_followup.py` | shipped | `self.logs.read` line `listen N sent no audio after 1000 ms` (tag `listen_guard`) when a follow-up opens with a dead mic path; host log `no follow-up listen after a line it said on its own` |
| Stop and talk-over: a tap during Speaking calls `AbortSpeaking`, which sends `abort`; the host cancels the turn and sends `tts stop`. A spoken stop is caught only on the host after speech to text. Wake-word interruption (second hit within 1 s, none inside a `no_barge` sentence plus 500 ms) is built only with `CONFIG_MAIPAI_TALK_OVER_AEC` | `turn.bridge`, `speech.player` | `fw:xiaozhi-esp32/main/application.cc:985`, `:1443`, `host/maipai_body/bodies/stackchan/xiaozhi/server.py:982`, `host/maipai_body/bodies/stackchan/turn.py:1124`, `fw:main/hal/maipai_barge_core.h:18`, `host/tests/test_bargein_tts.py` | partial | `self.logs.read` line `Abort speaking` (tag `Application`, `application.cc:1444`); wake barge: none read-only, the code is not in the nofont image (`fw:build-nofont/config/sdkconfig.h` has no `CONFIG_MAIPAI_TALK_OVER_AEC`) |

## Known gaps

- The unit never sends the `aec` field in `listen` messages (no match in `fw:xiaozhi-esp32/main/protocols/protocol.cc` or `application.cc`), so the host flag `_aec` stays false (`turn.py:1063`). The host then drops all uplink frames while the unit speaks (`turn.py:985`) and ignores the mic for 0.9 s after playback (`turn.py:990`), even on a talk-over build.
- `turn.py:40` sizes `LEAD_FRAMES` (14) and the catch-up (10 more) against a unit decode queue of 40 frames. The tree holds 20 (`fw:xiaozhi-esp32/main/audio/audio_service.h:43`, 1200 ms over 60 ms frames), and a packet that meets a full queue is dropped (`audio_service.cc:733`, default `wait = false`). `IN_FLIGHT_SOFT_CAP` is 30.
- `docs/dev/systems/turn.md` says `turn.state` is designed, and doc 70 names `mp_turn_state_set`. Neither exists in the firmware tree (no match under `fw:main` or `fw:xiaozhi-esp32/main`). The states are the stock device state plus the host copy.
- The wake phrases the host uses to mark `no_barge` sentences are `hey maipai`, `hey mai pai`, `hey my pie` plus each person's own phrase (`host/maipai_body/bodies/stackchan/barge.py:12`). The firmware wake model is `HISTACKCHAN`. A sentence that says the model's phrase is not marked.
- The host stop-word detector in `commons/bot-host/src/maipai_bot_host/speech/barge.py` serves the run loop (`run_loop.py:80`); the StackChan turn bridge does not use it. On the robot a spoken stop is the fixed list in `stop_phrases.py` after speech to text.

## Unproven

- UNPROVEN: that a real reply overflows the unit's 20-frame decode queue. The host numbers allow 24 frames in flight after a catch-up. Deciding check: host log line `StackChan playback: ... max in flight N` with N above 20, together with a gap in the spoken reply.
- UNPROVEN: the live end-of-speech setting in Home mode. `wait_after_talking` is read only for the local backend (`turn.py:1587`); in Home mode the hub's recognizer ends the speech (`speech/stt_stream.py:6`). Deciding check: the host log line `speech-to-text ended` timing against the last loud sound (`after N s after the last loud sound`).
- UNPROVEN: that the first words are kept after the wake cue. The host drops `cue_ms` of uplink (at most 0.6 s, default 0.3 s) and the pre-roll is not built (see `wake-and-audio`). Deciding check: the host log lines `speech-to-text ended (final, N characters)` for one-breath questions such as "hi stack chan what time is it".

## From the code

Everything below is read from the code on each run.

Unit tools (4): `self.audio_speaker.set_volume`, `self.bench.barge_test`, `self.filler.play`, `self.filler.status`.

Build switches its patches add (2): `CONFIG_MAIPAI_MIC3_GAIN_DB`, `CONFIG_MAIPAI_TALK_OVER_AEC`.

Settings keys (9): `robot.announce.enabled`, `robot.repeat.enabled`, `robot.speech.adaptive`, `robot.speech.rtf_high`, `robot.speech.rtf_low`, `robot.speech.load_high`, `robot.speech.load_low`, `robot.speech.calm_utterances`, `robot.speech.preroll_ms`.

Firmware files its patches touch (14; the number is how many patches): `firmware/xiaozhi-esp32/main/application.cc` (6), `firmware/main/Kconfig.projbuild` (1), `firmware/main/hal/maipai_barge.cc` (1), `firmware/main/hal/maipai_barge.h` (1), `firmware/main/hal/maipai_barge_core.h` (1), `firmware/main/hal/maipai_bench.cc` (1), `firmware/main/hal/maipai_face.cc` (1), `firmware/main/hal/maipai_filler.cc` (1), `firmware/main/hal/maipai_filler.h` (1), `firmware/main/hal/maipai_filler_core.h` (1), `firmware/xiaozhi-esp32/main/application.h` (1), `firmware/xiaozhi-esp32/main/audio/audio_service.cc` (1), `firmware/xiaozhi-esp32/main/audio/audio_service.h` (1), `firmware/xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc` (1).

## Patches

9 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `014` | 014-wifi-awake-while-speaking | application.cc |
| patch `016` | 016-speech-open-at-tts-start | application.cc, audio_service.cc, audio_service.h |
| patch `061` | 061-stop-while-speaking | application.cc |
| patch `034` | 034-host-idle-command | application.cc |
| patch `068` | 068-state-guard-and-listen-restart | application.cc |
| patch `TB03` | TB03-while-it-thinks-filler | maipai_face.cc, maipai_filler.cc, maipai_filler.h, maipai_filler_core.h |
| patch `SF18` | SF18-barge-decisions-core | maipai_barge_core.h |
| patch `SF29` | SF29-talk-over-aec-and-barge-in | Kconfig.projbuild, maipai_barge.cc, maipai_barge.h, application.cc and 1 more |
| patch `SF42` | SF42-bench-barge-test-silent | maipai_bench.cc, application.h |

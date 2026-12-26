# How it works: Wake word and audio front end

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `wake-and-audio`. Systems: `hear`. Status: partial. Checked against the code of 2026-11-25.

Two microphone slots feed one audio front end on the unit. Slot 0 is the microphone. Slot 1 is the echo reference. The front end runs the echo canceller, a voice detector and the wake word model. When the model hears the wake phrase, the unit's wake handler checks mute and lock, plays the listening cue, and sends `listen detect` with a turn id to the host. The host then hears the person and decides when they stopped. The unit ends a listen by itself only when nobody speaks for 8 seconds, after 60 seconds, or when no audio frame left in 1 second. Mute stops all of it: a muted unit reads nothing from the mic, so the wake engine is not fed. Following a television (patch MT01, host `follow_reactions.py`): while the setting `robot.follow_reactions` is on (off by default) and Home says it is listening, the host leases idle microphone audio for 15 seconds at a time. It goes as its own text frame, never to turn handling, is held in memory only, and stops on mute, full quiet, lock, night, a conversation or the robot speaking. The hearing icon is green while it runs.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Mic capture: ES7210 in 4-slot TDM, slot 0 is the mic (60 dB asked), slot 1 is read as the second channel | `hear.mics` | `fw:main/hal/board/config.h:8`, `fw:main/hal/board/stackchan.cc:759`, `fw:xiaozhi-esp32/main/boards/m5stack/core-s3/cores3_audio_codec.cc:291`, `fw:xiaozhi-esp32/main/audio/audio_service.cc:244` | shipped | Log line `wake self-test: {"result":"alive",...,"fed":N,"fetched":M,...}` (tag `MAIPAI-WAKE`) through `self.logs.read`; alive means fed is 10 or more and fetched is 5 or more in 1.5 s (`fw:main/hal/maipai_wake_core.h:13`) |
| Echo cancel, always on: input format `MR`, `aec_init` true, canceller enabled while the wake word is armed (patch L01R). Owner rule: it is never turned off | `hear.wake` | `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:161`, `:182`, `:427`, `host/tests/test_wake_aec_always_on.py` | shipped | Boot log of tag `AfeAudioEngine` prints the front end pipeline (`print_pipeline`, line 234) with an aec stage; only readable through `self.logs.read` while the boot lines are still in the ring |
| Wake engine: WakeNet inside the AFE (`AFE_TYPE_FD`, `AFE_MODE_LOW_COST`), voice detector `VAD_MODE_0` with 100 ms, noise suppression and AGC off. A hit clears the armed bit, then the handler re-arms | `hear.wake` | `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:175`, `:192`, `:511` | shipped | `self.logs.read` line `Wake word detected: <word> (state: N)` (tag `Application`, `fw:xiaozhi-esp32/main/application.cc:1150`) |
| Wake model and phrase: `CONFIG_SR_WN_WN9L_HISTACKCHAN_TTS3`, loaded from the assets partition (patch 030). The phrase text is read from the model at boot | `hear.wake_model` | `fw:sdkconfig.defaults:15`, `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:119`, `patches/030-load-local-assets.patch` | shipped | `self.logs.read` boot lines `Model N: <name>` (tag `AfeAudioEngine`, line 93); `self.assets.list` for the asset partition |
| Listening window and its end: states idle, listening, speaking; unit guard ends a listen after 8 s with no voice (`kFollowUpListenSeconds`), 60 s cap (`kListenCapSeconds`), and `no_audio` after 1.0 s with no frame sent (LG01, LG02). Each listen message carries `turn_id` and `cue_ms` (LG03). The host ends a normal turn first (see `voice-turn`) | `hear.window` | `fw:xiaozhi-esp32/main/application.cc:48`, `:363`, `fw:main/hal/maipai_listen_guard_core.h:15`, `fw:main/hal/maipai_listen_end_core.h:10`, `fw:main/hal/maipai_listen_guard.cc:42`, `fw:xiaozhi-esp32/main/protocols/protocol.cc:78`, `host/tests/test_listen_end_core.py` | shipped | `self.logs.read` line `State guard returning listening to idle after N seconds` (tag `Application`) and `listen N sent no audio after 1000 ms` (tag `listen_guard`) |
| Pre-roll (600 ms ring of frames sent first) and `cue` marks on frames: the pure ring rules exist, nothing calls them | `hear.window` | `fw:main/hal/maipai_listen_end_core.h:11`, `:55`, `:65` | partial | none read-only: no pre-roll field or log line exists in the tree |
| Mute and the privacy read: mute or full quiet makes `ReadAudioData` return nothing and refuses to arm the wake word, voice processing and listening; a wake that arrives after the mute is dropped | `hear.mute` | `fw:main/hal/maipai_privacy.cpp:87`, `:206`, `fw:xiaozhi-esp32/main/audio/audio_service.cc:245`, `:793`, `:850`, `fw:main/hal/hal_mcp.cpp:739` | shipped | `self.privacy.get` fields `muted`, `quiet`, `mic_off`, `mic_off_verified`, `mute_source`, `mic_regs` (written by `maipai_privacy_report`) |
| Wake diagnostics WD01: one `wake_seen` event per detection with `state`, `state_name`, `word`, `accepted`, `why` (`muted`, `locked`, `no_protocol`, `barge_first_hit`, or empty), `since_ms`, `fed`, `fetched`. The host logs it as `unit wake seen` and never treats it as a touch | `hear.wake` | `fw:xiaozhi-esp32/main/application.cc:1105`, `:1127`, `host/maipai_body/app.py:1935`, `host/maipai_body/bodies/stackchan/companion.py:58`, `host/tests/test_wake_seen_log.py` | shipped | An accepted wake leaves the `Wake word detected` log line (above). The event itself is read with `self.robot.get_events`, which is not on the lab host list; the host log label is `unit wake seen` |
| Wake self-test T03: the host sends the system command `wake_selftest`; the unit counts fed and fetched frames over 1.5 s, answers `wake_selftest` with `result`, `why`, `fed`, `fetched`, `repaired`, and re-arms the wake word once when the feed or the engine is stuck | `hear.wake` | `fw:main/hal/maipai_wake.cc:62`, `fw:main/hal/maipai_wake_core.h:24`, `fw:xiaozhi-esp32/main/application.cc:873` | shipped | `self.logs.read` line `wake self-test: ...` (tag `MAIPAI-WAKE`) |
| Talk-over front end (patches SF15, SF22, SF29): MIC3 speaker loopback as the reference with its own gain, wake-word interruption while speaking. Compiled out of the nofont image | `hear.mics` | `fw:main/Kconfig.projbuild:435`, `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:2`, `fw:main/hal/maipai_mic3.cc` | partial | none read-only: `self.bench.mic3_check` changes state and exists only on a bench image built with `CONFIG_MAIPAI_TALK_OVER` and `CONFIG_MAIPAI_SERIAL_TOOLS` (both absent from `fw:build-nofont/config/sdkconfig.h`) |

## Known gaps

- Doc 70 names switches `CONFIG_MAIPAI_WAKE_DET_MODE`, `CONFIG_MAIPAI_FOLLOWUP_S`, `CONFIG_MAIPAI_STOP_WORD`, `CONFIG_MAIPAI_PREROLL` and seams `mp_wake_config`, `mp_voice_on_wake`. None exists in the firmware tree (no match in `fw:main/Kconfig.projbuild` or any source). Follow-up seconds and the cap are constants in `fw:xiaozhi-esp32/main/application.cc:48`.
- The tool `self.audio.listen` named in `docs/design/foundation/70-voice-wake-and-listening.md` does not exist. The only listen tool the tree registers is `self.listen.test` (`fw:main/hal/maipai_listen.cc:222`), which plays the cues.
- Two comments in `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:166` and `:233` still say the second channel is MIC2 and that no AEC stage exists. The code below them (L01R) and `fw:xiaozhi-esp32/main/boards/m5stack/core-s3/cores3_audio_codec.cc:18` (slot 1 is the speaker loopback) say otherwise. The tree wins.
- The firmware stop word model is never loaded (`kStopWordProbe` is false, patch L09). The host also spots its closed stop phrase list during playback when the unit hello reports AEC on; it sends playback uplink only to the spotter, not speech to text. The host spotter needs the optional `kws` extra and a pinned model synced from MaiPai Home. Evidence: `fw:xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc:32`, `:149`, `host/maipai_body/bodies/stackchan/turn.py`, `commons/bot-host/src/maipai_bot_host/speech/kws.py`.
- Deafness after hours, the reason for L01, has no fix in the tree. The rule is that the canceller stays on; the 3 hour soak on build 12522 is the check (`docs/design/foundation/70-voice-wake-and-listening.md`, "Finding and hard rule").

## Unproven

- UNPROVEN: the WakeNet trigger mode (90 or 95). Our code never writes `afe_config->wakenet_mode`, so the value is the library default of `afe_config_init`. Deciding check: read the default in the esp-sr closed library for this target (`fw:managed_components/espressif__esp-sr`), or bench-measure.
- UNPROVEN: the exact wake phrase string. The model name is `WN9L_HISTACKCHAN_TTS3`, and the phrase is read from the model by `esp_srmodel_get_wake_words` at boot (`afe_audio_engine.cc:126`). Deciding check: the `word` field of a `wake_seen` event, or the `Wake word detected: <word>` log line.
- UNPROVEN: that the reference channel (slot 1) carries a usable speaker signal in the default image. The talk-over gain for that slot is set only under `CONFIG_MAIPAI_TALK_OVER` (`cores3_audio_codec.cc:300`), so the default image leaves it at the chip default. Deciding check: `self.bench.mic3_check` on a bench image with talk over built in.
- UNPROVEN: that the unit stays able to hear the wake phrase after hours with the canceller on. Deciding check: `wake_selftest` reads `alive` every minute through the soak, plus a real voice at 1 m counted in `wake_seen` after hour 3.
- UNPROVEN: speaking-time uplink is not measured on the unit yet. SW01 keeps the AFE voice-processing path on only when the host sends stop_uplink=true and leaves wake detection off. Deciding check: the check-after-flash procedure in SW01, including the live memory readings.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.privacy.get`: `muted`, `mic_off`, `mic_off_verified`, `mute_source`, `local_unmute`

## From the code

Everything below is read from the code on each run.

Unit tools (11): `self.audio.listen`, `self.bench.firstrun`, `self.bench.firstrun_loop`, `self.bench.idle_stream`, `self.bench.mic3_check`, `self.bench.servo_rate`, `self.listen.test`, `self.media.listen`, `self.privacy.get`, `self.privacy.set`, `self.privacy.set_policy`.

Build switches its patches add (6): `CONFIG_MAIPAI_GAP_TRACE`, `CONFIG_MAIPAI_IDLE_STREAM`, `CONFIG_MAIPAI_PLAY_BUFFER`, `CONFIG_MAIPAI_REPLY_PAUSE`, `CONFIG_MAIPAI_TALK_OVER`, `CONFIG_MAIPAI_WIFIDIAG`.

Settings keys (4): `robot.muted`, `robot.quiet`, `robot.vision_off`, `robot.mute.local_unmute`.

Firmware files its patches touch (63; the number is how many patches): `firmware/xiaozhi-esp32/main/application.cc` (15), `firmware/xiaozhi-esp32/main/audio/audio_service.cc` (10), `firmware/xiaozhi-esp32/main/audio/engines/afe_audio_engine.cc` (8), `firmware/main/Kconfig.projbuild` (6), `firmware/xiaozhi-esp32/main/boards/m5stack/core-s3/cores3_audio_codec.cc` (6), `firmware/main/hal/hal_mcp.cpp` (4), `firmware/xiaozhi-esp32/main/boards/m5stack/core-s3/cores3_audio_codec.h` (4), `firmware/xiaozhi-esp32/main/protocols/protocol.cc` (4), `firmware/main/hal/maipai_listen.cc` (3), `firmware/xiaozhi-esp32/main/application.h` (3), `firmware/xiaozhi-esp32/main/audio/audio_service.h` (3), `firmware/main/hal/board/hal_bridge.h` (2), `firmware/main/hal/board/stackchan_camera.cc` (2), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/main/hal/maipai_bench.cc` (2), `firmware/main/hal/maipai_listen.h` (2), `firmware/main/hal/maipai_media_tap.cc` (2), `firmware/main/hal/maipai_mic3.cc` (2), `firmware/main/hal/maipai_privacy.cpp` (2), `firmware/main/hal/maipai_wake.cc` (2) and 43 more.

## Patches

35 of 650 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `030` | 030-load-local-assets | application.cc |
| patch `106` | 106-privacy-core | stackchan_camera.cc, hal.cpp, hal_mcp.cpp, hal_ws_avatar.cpp and 5 more |
| patch `107` | 107-mic-guards | application.cc, audio_service.cc |
| patch `049` | 049-stop-word | sdkconfig.defaults, application.cc, audio_engine.h, audio_service.cc and 4 more |
| patch `T03` | T03-wake-cue-and-selftest | maipai_wake.cc, maipai_wake.h, maipai_wake_core.h, application.cc and 1 more |
| patch `L01` | L01-wake-no-echo-reference | afe_audio_engine.cc |
| patch `L03` | L03-followup-window-8s | application.cc |
| patch `L07` | L07-privacy-source-and-touch-debounce | stackchan_display.cc, maipai_privacy.cpp, maipai_touch_core.h |
| patch `L08` | L08-no-connecting-flash | application.cc |
| patch `L09` | L09-stop-word-not-probed | afe_audio_engine.cc |
| patch `Y03` | Y03-opus-decode-above-the-screen-task | audio_service.cc |
| patch `TB01` | TB01-listening-cues | hal_bridge.h, hal_io_expander.cpp, maipai_listen.cc, maipai_listen.h and 9 more |
| patch `SF03` | SF03-listening-guard-follows-voice | maipai_listen_guard_core.h, application.cc |
| patch `SF12` | SF12-listen-ended-event | application.cc |
| patch `SF15` | SF15-talk-over-mic3-step0 | Kconfig.projbuild, hal_mcp.cpp, maipai_mic3.cc, maipai_mic3_core.h and 3 more |
| patch `SF22` | SF22-talk-over-slot-setting | Kconfig.projbuild, cores3_audio_codec.cc |
| patch `SF26` | SF26-bench-slot-firstrun-tool | maipai_bench.cc, maipai_linkpsk.cc, maipai_mic3.cc, cores3_audio_codec.cc and 1 more |
| patch `SF27` | SF27-bench-servo-rate-firstrun-loop | Kconfig.projbuild, maipai_bench.cc, maipai_firstrun_wire.cc, maipai_firstrun_wire.h and 3 more |
| patch `WD01` | WD01-wake-diagnostics | application.cc |
| patch `LG01` | LG01-listen-end-core | maipai_listen_end_core.h |
| patch `LG02` | LG02-listen-guard-wiring | maipai_listen_guard.cc, maipai_listen_guard.h, application.cc, protocol.cc |
| patch `LG03` | LG03-cue-ms-in-listen | maipai_listen.cc, maipai_listen.h, protocol.cc |
| patch `L01R` | L01R-wake-aec-always-on | afe_audio_engine.cc |
| patch `WD01` | WD01-wifi-join-failure-screen | CMakeLists.txt, Kconfig.projbuild, hal_bridge.h, stackchan_display.cc and 6 more |
| patch `SF290` | SF290-reply-stutter-guard-buffer-pause-and-gap-trace | Kconfig.projbuild, stackchan_camera.cc, maipai_kit.cc, sdkconfig.gaptrace.defaults and 3 more |
| patch `SF298` | SF298-audio-afe-task-above-the-screen-and-quiet-log | afe_audio_engine.cc |
| patch `SF299` | SF299-i2s-underrun-recorder | audio_service.cc, cores3_audio_codec.cc |
| patch `SF300` | SF300-audio-output-task-above-the-face-on-core-1 | audio_service.cc |
| patch `SF301` | SF301-opus-task-priority-8 | audio_service.cc |
| patch `WM01` | WM01-wake-miss-ring | afe_audio_engine.cc |
| patch `WM02` | WM02-aec-reference-trace-and-feed-drops | afe_audio_engine.cc |
| patch `SW01` | SW01-stream-mic-while-speaking | application.cc, application.h |
| patch `MT01` | MT01-idle-mic-lease | hal_mcp.cpp, maipai_banner.cc, maipai_hearspeak.cc, maipai_media_tap.cc and 7 more |
| patch `LW01` | LW01-host-opens-the-microphone | maipai_listen.cc, maipai_listen_open_core.h |
| patch `IS01` | IS01-idle-stream-opus-voiced-bench | Kconfig.projbuild, hal_mcp.cpp, maipai_idle_stream.cc, maipai_idle_stream.h and 6 more |

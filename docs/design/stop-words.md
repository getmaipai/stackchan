REBUILD host stop-word spotting: the unit hello already advertises AEC, but the host turn bridge did not carry that flag into playback.
SKIP firmware changes: host-side uplink is the shortest route, and AEC remains enabled.
Placement: body half in host/maipai_body and the StackChan host bridge; no firmware files changed.
AEC hello features now set the bridge session flag before audio arrives; listen messages can still update it.
During speaking with AEC on, Opus uplink decodes to 16 kHz blocks for stop spotting only; it never reaches STT or an audio store.
On a match, the host flushes playback, cancels reply and speculation work, logs one stop-word line, goes idle, and blocks stray audio from opening a turn.
English phrases: stop, stop it, be quiet, quiet, shut up, enough, cancel, never mind, hush.
Phrase behavior is substring-like, so “stop by the shop” can stop a reply; each sentence start gets a 50 ms dead zone.
The AI > Speech page has a per-unit Stop words switch, on by default; saved false disables detector loading.
The switch is translated in English, Spanish, French, German, Portuguese, and Italian; phrase models for the other five languages are not available.

Live status 2026-12-07 (not yet proven): three causes kept the robot from stopping on the first "stop". (1) The pinned keyword model was missing on a host with no Home; the Mini AI setup now downloads it and checks it against the pin. (2) The unit hello never says it has echo cancellation, so the host trusts the unit's own echo-cancel reports instead. (3) The unit sent no microphone audio while speaking; patch SW01 sends it when the per-unit Stop words setting is on, and was flashed as build 13523. Offline, the spotter hears a synthesized "Stop". The live hit rate after the flash was not measured: the live test was called off for a meeting, so there is no "3 of 3" result yet. SW01 turns off wake-word detection while the robot speaks when Stop words is on, so "Hi, Stack Chan" cannot interrupt a reply; that trade-off is also unmeasured.

## One spotter, a summary per reply, a replay tool (2026-12-07)

Placement: body half, host (`host/maipai_body/bodies/stackchan/turn.py`, `commons/bot-host/src/maipai_bot_host/speech/kws.py`). Verdict: REBUILD small. No firmware change.

Why: the live log showed one "stop word heard" all day, a "stop" at about 19:59 that did not stop the reply, and "stop-word spotter loaded" 0.3 to 0.9 s after the first speaking-time packet of every reply. The spotter was built per reply, so the first second of every reply was not listened to.

What the host does now:
- ONE spotter (`StopWordsDetector`, 16 kHz) serves the whole host. When the pinned keyword model is already on disk and some unit has Stop words on, a background thread loads and warms it at host start (`warm_stop_words`). Otherwise the first reply loads it once. Between replies and sentences only the stream is reset (`reset`); the model is never reloaded.
- Gating is unchanged and still costs nothing while off: no unit with Stop words on, or no keyword model on disk (no Mini AI setup, no synced model), means nothing is imported or loaded at start and nothing is downloaded. The first reply then tries the lazy load and logs the same plain warning as before. The host has no other brain gate: the unit's own Stop words switch and the AEC flag decide, whichever brain answers.
- Bug found on the way: the voice path read `stop_words` from a pref table that never held it, so the host never saw the switch off. `Polish.turn_prefs` now returns it from the unit's saved settings.
- One log line at the end of every spoken reply while the switch is on (numbers only, no audio, no words): `stop-word summary: packets N (spotted M), uplink rms median X peak Y, spotter hypotheses seen: [..], hit: phrase|none, detector reused yes|no, speaking seconds S`. `packets` are speaking-time uplink packets that arrived; `spotted` is how many reached the spotter (the rest were dropped because the unit reported no echo cancellation). `rms` and `peak` are full scale (1.0) of the decoded 16 kHz uplink.
- The sherpa-onnx keyword spotter reports only a phrase it accepted, never a partial transcript. So `hypotheses` stays `[none]` unless the debug folder below is set; then a second stream at threshold 0.05 lists the phrases it nearly accepted as `phrase@seconds`.

Local debug recording (OFF by default, never part of a release):
- Set `MAIPAI_STOP_DEBUG_DIR=/some/folder` in the host's environment and restart it. The host then keeps the last 5 speaking-time uplink clips there as `stop-<time>.wav` (16 kHz mono, decoded) with `stop-<time>.json` (the summary numbers). It logs one warning at load time that it records microphone audio. Delete the folder when done; nothing else reads it.
- Replay a clip: `cd host && MAIPAI_KWS_MODELS_DIR=<model folder> uv run python ../scripts/stop-replay.py replay <clip.wav> --probe`.

Replay tool, `scripts/stop-replay.py` (no audio is played; wavs are only read and written):
- `replay WAV_OR_DIR... [--probe] [--opus] [--threshold T --score S --phases N --max-paths N]` feeds each clip through the real spotter (`kws.build_stop_detector`, the call the host makes) and prints hits, times and near misses. `--opus` sends the audio through 60 ms Opus packets and the host's own `PlaybackStopAudio`. File names `pos__<phrase>__...` must hit, `neg__...` must not; the exit code is 1 on any false stop.
- `sweep ...` tries settings over labeled clips in parallel. `make-corpus` builds them (below).
- The model folder is `MAIPAI_KWS_MODELS_DIR` (the four model files and `bpe.model`, what `ensure_kws_model` unpacks) or the host cache.

Tuning set (synthetic, so the numbers rank settings; they are not the live hit rate):
- 360 positives: 9 phrases, 10 macOS `say` voices, each alone and over a robot reply at 12, 6 and 0 dB below the word (a working echo canceller leaves roughly the first two; 0 dB is a floor).
- 190 negatives: 25 hand-written robot replies at two levels (50 clips, the "designed" set), 120 sentences from `docs/user` in the robot's own voice (Piper en_US-lessac-medium, speaker 0, the voice of `clip_voice.json`) at two levels, and 20 lines of other people talking. None contains a stop phrase.
- No debug clips existed to add: no live host was touched and no robot was used.

What the sweep found (hit counts are of 360 positives; "clean or 12 dB" is the 180 conditions a working canceller leaves; false stops are of 190 negatives; raw 16 kHz audio unless noted):

| Setting | Hits | Clean or 12 dB | "stop" | False stops |
| --- | --- | --- | --- | --- |
| Before: threshold 0.25, 1 stream, 4 paths | 141 (39%) | 114 (63%) | 14 of 40 | 3 |
| After: threshold 0.15, 2 streams, 4 paths | 180 (50%) | 141 (78%) | 18 of 40 | 3 |
| 3 streams, threshold 0.15 | 187 (52%) | 145 (81%) | 18 of 40 | 6 |
| 4 streams, threshold 0.15 | 193 (54%) | 149 (83%) | 21 of 40 | 7 |
| 4 streams, 16 paths, threshold 0.25 | 193 (54%) | 148 (82%) | not run | 15 |
| 4 streams, 32 paths, score 2.0, threshold 0.1 (first 50 negatives only) | 327 (91%) | not run | not run | 36 of 50 |

- Through Opus and `PlaybackStopAudio` (the real uplink path): before 123 of 360 hits and 3 false stops; after 160 of 360 hits and 6 false stops (4 at the loud level, 2 at the residual level).
- Phrase scores after (raw): "stop" 18 of 40, "quiet" 16 of 40, "shut up" 20 of 40. By background after: clean 78 of 90, 12 dB 63 of 90, 6 dB 29 of 90, 0 dB 10 of 90.
- The rule "do not let the robot's own voice trigger it" holds on the designed set: 0 false stops in 50 clips of 25 robot replies. The 120 extra sentences found 3 phonetic collisions that the shipped settings already had ("set up" heard as "shut up", "installs" as "quiet"); the new settings keep exactly those 3 and add none on raw audio.
- Raising `keywords_score` to 1.5 or 1.75 buys hits (up to 94% at score 2.0) but 17 to 48 percent of the 190 negatives stop (54 to 76 percent of the first 50 at score 2.0). A wider beam (16 or 32 paths) doubles or triples false stops for about 4 points of hits. Neither shipped. BPE spelling variants of each phrase changed nothing.
- Why streams help: the streaming encoder decodes in 320 ms chunks, and a short word that ends near a chunk edge was missed (with the same word, the hit depended on where it fell in the chunk, 0 of 4 voices at some offsets). Streams started 160 ms apart put the edge elsewhere for one of them. They share the one loaded model; the cost is one more decode per block: on the Mac that built this, 1.3% of one core for one stream, 3.1% for two, 6.2% for four, only while the robot speaks.
- Limits: the confidence in "0 false stops" is thin (0 of 50 means under about 6 percent per reply at 95 percent). Spotting is acoustic, so a reply that says "set up" can stop itself. The next levers, once real clips exist, are an uplink level floor for a hit (the summary line now records the levels) and per-phrase thresholds.
- Not measured: the live hit rate, real voices, the real level after echo cancellation, and CPU on the Mac Studio host (the figures above are from the Mac that ran the sweeps). The summary line and the debug folder are how to get them.

LIVE STOP RESULT: 0 of 3 (2026-12-07, build 13523). Cause found: while the unit speaks, its AEC reference channel is empty (`unit aec trace` shows ref rms 1 against mic about 120, out about equal to mic), so the speaking-time uplink is the robot's own voice, never run through echo cancellation and boosted by the AFE gain to rms 0.5 with 14 percent of samples clipped. Transcribing the saved clip returns the robot's reply word for word; the spoken "Stop." is not audible in it. The host spotter and cancel path are fine (a hit on "enough" in the robot's own reply did cancel it); the audio they get cannot carry a stop word. Next: fix the reference path on the unit (firmware, needs a flash and the owner's go) or add an on-robot stop word; a host-side canceller using the known reply audio is the other option.

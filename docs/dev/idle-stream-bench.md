---
title: "Idle streaming for the name wake: what was built and the bench steps"
type: how-to
audience: developer
status: current
date: 2026-12-24
---
The unit can send idle microphone audio to the hub as Opus, voiced parts only, so the hub can listen for the robot's name. It is the bench image `devidle`, in no release. The hub side measured acceptable; these steps measure the unit side.

## What was built

- **Firmware patch IS01**, option `CONFIG_MAIPAI_IDLE_STREAM`, bench kind `devidle`. It rides on the idle microphone lease the hub already uses (patch MT01), so every gate stays: nothing streams while muted, in full quiet, locked, at night, dancing, in a conversation or while the unit plays sound. The hearing icon is green while it streams. A lease ends by itself within 20 s; Home renews it about every 5 s while `robot.follow_reactions` is on.
- **Encoder opened only while streaming:** the first chunk of a lease opens it (60 ms frames, 24 kbps), the end closes it. Its state and a 7.7 KB held chunk are over 256 bytes, so they sit in PSRAM.
- **Voice gate on the unit:** a 240 ms chunk goes out only when its level reaches rms 200 (settable), with the chunk before it and three after it, so a name's start is not cut.
- **Tool `self.bench.idle_stream`:** chunks sent and gated, uplink bytes, encoder time, lowest internal free and largest block while streaming, both cores' idle share, wake detections (all, while streaming, accepted while streaming).
- **Host:** the program decodes the frames (`idle_opus.py`). The name spotter (`presence/soft_word.py`) is not wired here; it needs a handler that takes the 16 kHz samples.

## Heap

The stream adds no internal allocation beyond a 100 byte record. The largest block (21.5 KB at its worst, floor 24 KB) is set at boot. Patch HP01 frees about 21 KB of tool names and descriptions, plus per-tool objects, from that boot region, so it is the likely source of room. That is a reading of the source, not a measurement: step 1 measures it on `devidle`, which has both patches.

## Before you start

Use the route and `tool` helper of the [release checklist](firmware-bench-checklist.md). Flash `devidle`.

## Steps

1. **Heap, stream off.** `tool '{"name":"self.version.get","args":{}}'` at 1 and 10 minutes. Pass: `internal_big` and `internal_min` at least 24,000. These are the baseline.
2. **Stream on.** Turn Home's `robot.follow_reactions` on. `tool '{"name":"self.bench.idle_stream","args":{"reset":true,"gate_rms":200}}'` shows `"streaming":true` within 10 s and the hearing icon is green. After 5 quiet minutes expect `gated` far above `sent`, `bytes` under 1,000 a minute, `enc_cpu_tenths` under 20.
3. **Heap, streaming.** After 10 quiet minutes, then 5 minutes of a television beside the unit (the gate stays open), read the tool. Pass: `block_min` and `free_min` at least 24,000, and `self.system.crash_info` empty.
4. **The unit's wake word still fires.** With the stream on, reset the counters and say the wake phrase 20 times at 1 meter, 10 s apart. Pass: `wake_accepted_streaming` is 20. Then turn the setting off, reset, say it 20 times again: that `wake_total` is the reference. Any fall from it fails.
5. **CPU.** Reset, stream on, 5 quiet minutes, read `idle0_tenths` and `idle1_tenths` (700 means 70 percent idle). Repeat with the stream off. Pass: core 0 idle within 100 of the off reading, and `enc_cpu_tenths` under 50 with the television on.
6. **A live Home turn.** With the stream on and the television playing, ask one question five times, then five times with the stream off. On the MacBook read `hub-diag turns` after each set. Pass: median first-audio time within 150 ms of off.
7. **Gates.** Mute the unit: within 2 s `streaming` is false and `chunks` stops growing; `self.media.listen` answers reason `muted`. Lock it: reason `locked`. Undo both: the stream returns on the next renewal.

## Report

Put the readings next to the pass lines, with the build hash, in `docs/dev/idle-stream-results.md`. Any fail keeps the option a bench kind and the name wake on the unit's own wake word.

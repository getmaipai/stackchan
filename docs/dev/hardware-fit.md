---
title: "What the StackChan unit can do for each Reachy-parity feature"
type: reference
audience: developer
status: current
date: 2026-12-24
---
For each feature the robot shares with Reachy Mini this page says who does the work, the limit with its source, and a verdict: works, degraded or not possible. Every number is labeled measured on the unit, measured on a stand-in, or documented. Check a feature here before building it.

## Echo cancel and two-way voice

The unit has the parts for echo cancel: the speaker loopback is wired as a microphone slot and the audio front end runs a canceller. Whether it works in the shipped image is not proven.

- On a bench image with the canceller built in, echo return loss was 66.6 dB median at volumes 35 and 60 (measured on the unit, 2026-11-18, [ES7210 note](es7210-mic-gain-and-slots.md)).
- On live build 13523 the reference channel was empty while the unit spoke: reference rms 1 against microphone rms about 120, output about equal to input, so the uplink was the robot's own voice (measured on the unit, 2026-12-07, [stop words](../design/stop-words.md)). A spoken "Stop." was inaudible in it and stopped the reply 0 of 3 times. The fix is firmware and is in the backlog ([plan](../plan/stop-word-barge-in.md)).
- The `aec` flag the unit sends with each listen says the canceller is compiled in and enabled. It does not say the reference carries sound.

What the host does about it: while the unit speaks, uplink goes only to the stop-word spotter and never to speech recognition or Home. After a reply ends the host ignores the microphone for 0.9 s (`ECHO_COOLDOWN_S`); two-way conversations keep that 0.9 s even when the flag says `aec` (a test covers it). Barge-in during a reply is therefore the unit's own wake word, not talking over it. Two-way voice still gives the faster first sound, because Home streams the reply and the host starts the unit after 4 packets instead of 14.

## Which firmware the release carries (2026-12-24)

**Decision.** The release image is the `nofont` kind (decision 37) built from every patch in `firmware/patches/ORDER`. It carries the notice card replace and `self.card.clear` (AC01), the avatar port the host enrolled (AV01), `on_cable` in the battery answer (C02), and MC01, SL01, SR01 and LW01. It is built with the talk-over and echo canceller options off. The echo canceller stays in the bench kind `devaec`, which `scripts/release.sh` refuses. A test (`host/tests/test_firmware_release_kind.py`) holds the end of ORDER and the option split.

**Why the echo canceller is not in the release yet.**

- The canceller works on a bench image: echo return loss 66.6 dB median at volumes 35 and 60 (measured on the unit, 2026-11-18, [ES7210 note](es7210-mic-gain-and-slots.md)).
- On the live build the reference channel was empty while the unit spoke (reference rms 1 against microphone rms about 120, measured on the unit, 2026-12-07, [stop words](../design/stop-words.md)). That is the release image without the talk-over option, so turning the option on is the fix under test, not a proven result.
- `devaec` has run on the owner's unit without a crash (measured on the unit, 2026-12-24), but the one check that proves the reference, `self.bench.mic3_check` answering `reference_ok`, is not recorded yet. It is Part B of the [bench checklist](firmware-bench-checklist.md).
- It costs memory: the largest free internal block fell from 38.9 KB to 30.7 KB on `devaec` (measured on the unit, 2026-12-24). The release has no such cost to pay for an unproven gain.

Promote the canceller to the release kind when `reference_ok` is true on `devaec` and a spoken "Stop." interrupts a reply in 3 of 3 tries. Then move the two options from `sdkconfig.talkover.defaults` and `sdkconfig.aec.defaults` into `sdkconfig.nofont.defaults` and change the test in the same commit.

**Heap.** The brief for this work named a 120,000 byte floor at one startup checkpoint. No such floor exists in the repo, the build gate or the bench scripts. The numbers that exist:

| Reading | Before | `devaec` | Gate floor | Source |
|---|---|---|---|---|
| Lowest internal free at the end of tool registration (`MCP-HEAP` "all tools"; before = 0.3.1) | 113,636 | 112,148 | none | measured on the unit, 2026-12-24 |
| Lowest internal free over a run | 33,484 | 33,484 | 24,000 | measured on the unit, [memory and CPU budget](../design/memory-and-cpu-budget.md) |
| Largest free internal block (before = the 2026-12-02 gate) | 38,912 | about 30,700 | 24,000 | same |

0.3.1 was already under 120,000, so that number was never a limit a shipped image met. The 1,488 byte drop at the checkpoint is inside the 33,484 byte run floor and nothing failed. What fails below the real floors is a screen build: before SF292 the lifetime minimum fell to 56 bytes between the Games and Actions pages and the largest block was 11,264 with Actions open ([memory and CPU budget](../design/memory-and-cpu-budget.md)). The run floor of 24,000 and block floor of 16,000 come from that failure.

What allocates at registration, counted in the release source: 206 tools. Their names total 3,895 bytes and their descriptions 53,788 bytes, of which 120 descriptions (17,129 bytes) are 255 bytes or less. The build sets `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=256`, so every one of those strings, and each tool's object, property list and handler, sits in internal RAM for the life of the unit. The table is read only when the host lists or calls a tool.

**Recovered: patch HP01** (`HP01-tool-table-in-psram.patch`) lets registration allocate from PSRAM first and puts the limit back when it ends. Estimated recovery 20 KB or more of internal RAM (the 21 KB of text, plus object and closure blocks; PSRAM keeps the 36,779 bytes of long descriptions it already held). That is an estimate from source, not a measurement: the bench checklist reads the real figure, and the pass lines there are the floors above. If the unit fails a pass line or crashes at boot, remove HP01 from ORDER and rebuild; nothing else depends on it.

**The image.** Built from `main` plus HP01 and IS01 (the idle-stream bench option, compiled out) with `scripts/fw-rebuild.sh` then `scripts/fw-build.sh <tree> nofont` (ESP-IDF 6.1.1, the pinned bases in `firmware/BASE`, no developer key, no release key, so it is the unsigned build `scripts/release.sh` signs):

| | |
|---|---|
| File | `~/esp/stackchan-rebuild/relfw3/firmware/build-nofont/maipai-stackchan.bin` |
| Size | 3,918,384 bytes (223,492 bytes under the 4,141,876 byte over-the-air limit; the floor is 65,536) |
| SHA-256 | `d4e0914ee096467b14888cd1b1a525d7c1ef16ebba2ed8b63a2918767c987c63` |

## Feature table

| Feature | Who does the work | Limit and label | Source | Verdict |
|---|---|---|---|---|
| Two-way voice | Unit: microphone, speaker, Opus. Host: relay and packing. Home: recognition, model, voice | Half duplex while the unit speaks (above). First reply chunk to first packet at the unit 245 ms (measured on a stand-in) | `host/tests/test_stackchan_latency.py`, `bodies/stackchan/duplex_voice.py` | degraded: faster, no talk-over |
| Barge-in and stop words | Unit: wake word detects while speaking. Host: stop-word spotter | Wake word twice interrupts (documented). Stop word 0 of 3 live (measured on the unit, 2026-12-07) | `docs/plan/stop-word-barge-in.md` | degraded: wake word works, "Stop" does not until the reference path is fixed |
| Wake word | Unit: audio front end with the canceller on | 3 of 3 wakes at 1 m with real voice on build 12522 (measured on the unit, 2026-11-25) | `docs/design/foundation/70-voice-wake-and-listening.md` | works |
| Look to wake | Unit: camera and microphone switch. Host: face detection and the shared hold gate. Home: setting `robot.wake.stare` | Camera stream 320 by 240 at about 3 frames a second (documented); a look is held 0.7, 1.0 or 1.5 s by sensitivity, a lost frame under 0.5 s is forgiven, 10 s cooldown (documented). Checked with test faces only, no person in front yet | `docs/dev/camera-quality.md`, `maipai_bot_host/presence/stare_wake.py` | degraded: at 3 frames a second a 1.0 s hold sees about 3 looks, so the wake comes 1.0 to 1.4 s after a look begins, plus the unit's listening cue |
| Face and person follow | Host detector on the camera stream; unit moves the head | Same 3 frames a second; face refresh on the unit 44.7 a second while moving (measured on the unit) is the screen, not the camera | `docs/dev/camera-quality.md`, `docs/dev/hardware-reference.md` | degraded: follows slowly, fine for a seated person |
| Speaker id | Home, from the uplink audio | Needs clean uplink; the uplink is clean only outside the unit's own speech (documented) | `docs/design/stop-words.md` | works when the person speaks alone |
| Smile reflex | Host gate; needs an expression model | No model chosen, so the gate never fires (documented) | `docs/design/behavior-parity.md` | not possible yet, not declared |
| Tipped-over sensing | Unit: BMI270 motion sensor reports to the host | Chip found at boot (measured on the unit); handling tests run on a stand-in | `host/maipai_body/bodies/stackchan/orientation.py` | works |
| Sleep face and sounds | Unit: screen and speaker; host chooses | Face refresh 3 to 7 ms (measured on the unit); built-in sounds Ogg Opus 16 kHz (measured, own files) | `docs/dev/hardware-reference.md` | works |
| Motion clips and dance | Unit: two servos, host sends head targets | About 40 head calls a minute; half range and 60 percent speed on any cable (measured on the unit) | `docs/dev/hardware-reference.md`, `docs/design/behavior-parity.md` | degraded: no eased move shape, no full dance on a cable |
| Head touch and wake by touch | Unit: Si12T chip | Chip found at boot (measured); zones inferred from source | `docs/dev/hardware-reference.md` | works |
| Hand gestures | Host on the camera stream; Home turns it on | Same 3 frames a second (documented) | `docs/dev/camera-quality.md` | degraded: a wave must last about a second |
| Battery and power sensing | Unit: AXP2101 gauge | Percent only, no current register; 100 percent on the cable (measured on the unit, 2026-11-18) | `docs/dev/hardware-reference.md` | works for plugged in and low; no time-to-empty |
| Encrypted link | Unit and host: TLS with a pre-shared key | Needs the `MAIPAI_LINK_PSK` build option (documented) | `docs/design/encrypted-link.md`, `firmware/configs/sdkconfig.full.defaults` | works on builds that include it |
| Care mood, pulse | Host and Home; no hardware limit | None | `docs/design/behavior-parity.md` | works |
| Sound direction | Unit microphones | Stacked microphones, under 1 dB level difference (measured on the unit, 2026-11-12) | `docs/dev/history/stackchan-sound-direction-2026-11-12.md` | not possible, not declared |

## Behavior gap, section C (2026-12-24)

One line per item: what the unit or host can measure, the evidence, and the verdict. Labels as above. Items 1 to 9 follow the gap report (`bot-behavior-gap-2026-12-24`).

| # | Behavior | Evidence | Verdict |
|---|---|---|---|
| 1 | Loudspeaker and self-voice guard (`speech/self_voice.py`, `self_voice_guard`) | The host holds both streams: the PCM it sends down and the decoded 16 kHz uplink. While the unit speaks the uplink is the robot's own voice: reference rms 1 against microphone rms about 120, output about equal to input, 14 percent of samples clipped (measured on the unit, 2026-12-07, build 13523, [stop words](../design/stop-words.md)). The guard compares six band energies per 20 ms, which clipping does not hide. Delay between send and echo is not measured; the guard searches 0 to 0.8 s and the host knows when each frame is due to play (lead of 14 frames, `LEAD_FRAMES`) | works as a gate on the host; it cannot clean the audio. Built, see the guard section below |
| 2 | Link watchdog (`link/watchdog.py`, `link_watchdog`) | The shared module pings the default gateway and the brain computer from the machine it runs on and runs that machine's network commands. Here that machine is the Home hub computer, shared by the household, so a bot must not reconnect it. The unit already recovers its own link in firmware: reconnect schedule 0.5 s doubling to 5 s then longer (patch SF64, back within about 6 s of a host restart, documented in the patch, not yet timed on a unit), a supervised reconnect task that reboots after 3 minutes without a beat (SF49), roaming off a weak signal (RM01, RM02). The host already restarts a unit that is connected but silent (`xiaozhi/watchdog.py`) | not possible as defined, so `link_watchdog` stays undeclared. The unit side is covered by firmware, the silent-unit case by `DeviceWatchdog` |
| 3 | Face hold over a voice from elsewhere (`presence/face_hold.py`); idle glance toward where a person last was (`presence/gaze_attend.py`) | Face hold refuses a head turn toward a voice bearing. The unit has no voice bearing (item 9), so nothing pulls the head toward a voice; the one voice-driven turn is the host's "speaker" look in `head_search.py`, which already stops at a face. The glance toward the last person is `head_search` reason "person" (the host's look after a face is lost, 3 frames a second camera, see Face and person follow) | face hold: nothing to hold against, no change. Idle glance: works, already built in `head_search.py`; the shared `GazeInterest` chooser needs scene objects the unit camera at 320 by 240 and 3 frames a second cannot give reliably, so it is not adopted |
| 4 | Silent start and quiet ready | Patch SF46: a muted unit or one in full quiet boots with no ready tone and no start-up alert  (documented in the patch, not yet checked on a unit). Quiet wakes (look, soft word, touch) play no listening tone: the host holds the uplink only for a tone the unit reports (`POPUP_HOLD_S`, `cue_ms`) | works in firmware; no shared definition exists in commons, so there is nothing to implement here |
| 5 | `send_clip`, `send_evidence` (`presence/source_feed.py`, capability `speaker_evidence_feed`, commons 0.73.0) | The host can cut a clip from the decoded uplink (`ClipCapture`, at most 8 s). The shared sample needs `VoiceBearing.voice_bearing_deg()`, and the unit has no voice bearing (item 9: under 1 dB between stacked microphones, measured on the unit, 2026-11-12). Commons says a bot that cannot hear a direction leaves the capability out | not possible as defined: `speaker_evidence_feed` stays undeclared. Home still learns people from the ordinary uplink and the face; asking commons for a clip-only capability is the coordinator's call |
| 6 | Natural move shape (`expression/curves.py`) | The servo task steps a spring animation at 50 writes a second with a speed ceiling of 400 degrees a second (SF28; steps measured at 24 to 43 a second after the fix), so a move already eases in and out. The host may send only 40 head calls a minute (patch 038), so host-side curves are impossible; the only place for a minimum-jerk glide is the firmware step | degraded to works: eased by the spring, not minimum jerk. Replacing the spring needs a unit trial of head feel; not built, no flash allowed in this run |
| 7 | Stillness sway | The face kit already carries a sway spring (`MKA_PARTS_SWAY_K` 40, zeta 0.9, patch SF229) and the idle blink and gaze (SF256, SF269). The head holds still on purpose (owner rule, head still when idle) | works for the face; the head stays still by rule. Unverified on a person in the room |
| 8 | Speaker priority (`speech/speaker_lease.py`, capability `speaker_lease`, commons 0.76.0) | The lease is a flock file for sounds that share one local loudspeaker. The unit's loudspeaker is on the unit: the host decides which sound it sends, one reply stream at a time per unit (`_play_until`), and the unit tracks why each sound played (SR01). A per-unit `Speaker(path=...)` on the host can arbitrate safety lines, Home replies and cues before they are sent; the unit's own firmware tones (charged, back online) bypass it | works for what the host sends; firmware tones are outside it. Built in `unit_speaker.py` (pin 0.82.0): one lease per unit, the reply holds it as Home's turn, a cue line is dropped while it is held. No safety line is sent by the host today, so SAFETY has no caller yet |
| 9 | Motor fault and voice bearing | Servos report position, load, voltage and temperature (inferred from the driver source); the one bench read probe (SF65) reads positions only, and no fault flag exists in the readings. Microphones are stacked, under 1 dB level difference (measured on the unit, 2026-11-12, [sound direction](history/stackchan-sound-direction-2026-11-12.md)) | motor fault: not possible, no fault signal, a load threshold would be a guess. Voice bearing: not possible, one microphone position |

New seams in commons 0.76.0, checked for StackChan:

- `presence/wake_bearing.py`: not possible, same reason as item 9 (no direction from stacked microphones).
- `expression/humane_move.py` (`humane_motion`): same limit as item 6; the host may send 40 head calls a minute, so the shape stays in firmware. Not declared.
- `presence/idle_gaze.py`: the host already glances in `head_search.py`; adoption waits for a person in front of a unit to judge it.
- `presence/head_owner.py`: the host already asks one gate for every head move (`head_gate.py`: never move when fallen, sideways or upside down; the firmware motion arbiter MA01 does the same on the unit). The shared owner adds voice-bearing rules the unit cannot use (item 9), so nothing new would run. Works already, not declared.
- `presence/ambient_light.py`: the seam reads camera exposure and gain, and its brightness points were measured on the Reachy camera. The unit has an LTR-553 light sensor that our firmware does not read (inferred from another project's notes, not measured on our unit), and the camera tool reports no exposure. Not possible until a firmware patch reads the sensor and someone measures points on the unit; not declared.

### Self-voice guard (item 1)

Built in `host/maipai_body/bodies/stackchan/self_voice_unit.py` on the shared `SelfVoiceGuard`. The playback feeds each sent frame at the time it is due to play; the capture feeds each decoded uplink block. A match silences that stretch so no ask reaches Home. Limit: the delay between send and hearing is assumed to be the send schedule plus up to 0.8 s of search, not measured on the unit. Check on the unit before relying on it: `unit aec trace` while a reply plays, then ask a question 1 s after the reply ends and confirm the log line `self voice:` does not appear for a real person's question and does appear when the reply is replayed from a phone next to the unit.

## What changed with this page

- No capability was removed: every declared capability works or is degraded, and none is too slow to matter. Look to wake and hand gestures are slow but stay off until Home turns them on.
- The two-way voice echo guard above was added, with a test.

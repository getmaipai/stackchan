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

## Feature table

| Feature | Who does the work | Limit and label | Source | Verdict |
|---|---|---|---|---|
| Two-way voice | Unit: microphone, speaker, Opus. Host: relay and packing. Home: recognition, model, voice | Half duplex while the unit speaks (above). First reply chunk to first packet at the unit 245 ms (measured on a stand-in) | `host/tests/test_stackchan_latency.py`, `bodies/stackchan/duplex_voice.py` | degraded: faster, no talk-over |
| Barge-in and stop words | Unit: wake word detects while speaking. Host: stop-word spotter | Wake word twice interrupts (documented). Stop word 0 of 3 live (measured on the unit, 2026-12-07) | `docs/plan/stop-word-barge-in.md` | degraded: wake word works, "Stop" does not until the reference path is fixed |
| Wake word | Unit: audio front end with the canceller on | 3 of 3 wakes at 1 m with real voice on build 12522 (measured on the unit, 2026-11-25) | `docs/design/foundation/70-voice-wake-and-listening.md` | works |
| Look to wake | Unit: camera and microphone switch. Host: face detection and the shared hold gate. Home: setting `robot.wake.stare` | Camera stream 320 by 240 at about 3 frames a second (documented); a look is held 0.7, 1.0 or 1.5 s by sensitivity, a lost frame under 0.5 s is forgiven, 10 s cooldown (documented). Checked with test faces only, no person in front yet | `docs/dev/camera-quality.md`, `maipai_bot_host/presence/stare_wake.py` | degraded: at 3 frames a second a 1.0 s hold sees about 3 looks, so the wake comes 1.0 to 1.4 s after a look begins, plus the unit's listening cue |
| Face and person follow | Host detector on the camera stream; unit moves the head | Same 3 frames a second; face refresh on the unit 44.7 a second while moving (measured on the unit) is the screen, not the camera | `docs/dev/camera-quality.md`, `docs/dev/hardware-reference.md` | degraded: follows slowly, fine for a seated person |
| Speaker id | Home, from the uplink audio | Needs clean uplink; the uplink is clean only outside the unit's own speech (documented) | `docs/design/stop-words.md` | works when the person speaks alone |
| Smile reflex | Host gate; needs an expression model | No model chosen, so the gate never fires (documented) | `docs/design/reachy-parity.md` | not possible yet, not declared |
| Tipped-over sensing | Unit: BMI270 motion sensor reports to the host | Chip found at boot (measured on the unit); handling tests run on a stand-in | `host/maipai_body/bodies/stackchan/orientation.py` | works |
| Sleep face and sounds | Unit: screen and speaker; host chooses | Face refresh 3 to 7 ms (measured on the unit); built-in sounds Ogg Opus 16 kHz (measured, own files) | `docs/dev/hardware-reference.md` | works |
| Motion clips and dance | Unit: two servos, host sends head targets | About 40 head calls a minute; half range and 60 percent speed on any cable (measured on the unit) | `docs/dev/hardware-reference.md`, `docs/design/reachy-parity.md` | degraded: no eased move shape, no full dance on a cable |
| Head touch and wake by touch | Unit: Si12T chip | Chip found at boot (measured); zones inferred from source | `docs/dev/hardware-reference.md` | works |
| Hand gestures | Host on the camera stream; Home turns it on | Same 3 frames a second (documented) | `docs/dev/camera-quality.md` | degraded: a wave must last about a second |
| Battery and power sensing | Unit: AXP2101 gauge | Percent only, no current register; 100 percent on the cable (measured on the unit, 2026-11-18) | `docs/dev/hardware-reference.md` | works for plugged in and low; no time-to-empty |
| Encrypted link | Unit and host: TLS with a pre-shared key | Needs the `MAIPAI_LINK_PSK` build option (documented) | `docs/design/encrypted-link.md`, `firmware/configs/sdkconfig.full.defaults` | works on builds that include it |
| Care mood, pulse | Host and Home; no hardware limit | None | `docs/design/reachy-parity.md` | works |
| Sound direction | Unit microphones | Stacked microphones, under 1 dB level difference (measured on the unit, 2026-11-12) | `docs/dev/history/stackchan-sound-direction-2026-11-12.md` | not possible, not declared |

## What changed with this page

- No capability was removed: every declared capability works or is degraded, and none is too slow to matter. Look to wake and hand gestures are slow but stay off until Home turns them on.
- The two-way voice echo guard above was added, with a test.

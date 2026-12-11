# Top-row icons: camera, face, microphone, speaker, brain

Four icons sit at the right end of the top row, always on: a camera, a face, a microphone (hearing) and a speaker (speaking). They tell you at a glance what the robot can do and is doing right now. Firmware patches `HS01` (microphone, speaker) and `HS02` (camera, face, colors), rules in `maipai_hearspeak_core.h`, test `host/tests/firmware/hearspeak_core_test.c`.

The unit owns every state. The two facts it cannot see are whether the speech engines work (the host reports that, `self.speech.health`, `host/maipai_body/speech_health_push.py`) and, when the host's face model finds a face, that it did (`self.banner.face_seen`, `host/maipai_body/bodies/stackchan/face_seen.py`; the unit's own detector calls the same function).

## What each state looks like

One palette shared with the light ring (`mhs_color`, `mhs_opa`; the list and the gaps are in `light-palette.md`): every idle icon is white at about 28 percent opacity (`MHS_IDLE_OPA` 72, one constant; true per-object alpha, so no layer buffer), an active icon is fully opaque in its own color, and an off icon is a gray at full opacity with an amber cross. None of the four icons is ever red: red is kept for security alerts. A state is never told by color alone: the active pictures change shape or move.

| Icon | Idle (white, 28% opacity) | Active (full opacity) | Off (gray, amber cross) |
|---|---|---|---|
| Camera | a camera pictogram: rounded body, viewfinder bump, lens ring, small flash dot, in outline | pink, body filled, lens ring and dot dark, while a photo is taken, a remote viewer watches or a recording runs; holds 1.2 s so a quick shot is seen; a photo also flashes the lens ring white for 150 ms (patch `HS03`) | vision off (privacy look off) or full quiet |
| Face | head outline, eyes, smile | violet, the outline pulses, while a face is seen; holds 1.2 s after the last report | vision off or full quiet |
| Microphone | microphone outline | green (the ring's live-microphone color), filled, sound marks pulse at both sides, while listening | mute, full quiet, a dance, the speech-to-text engine down, or the host link down |
| Speaker | speaker outline | cyan, two sound bars appear one after the other, while speaking | full quiet, output volume 0, or the text-to-speech engine down |
| Brain (patch `HS05`) | two lobes in outline | thinking: white, the outline pulses; getting data: violet with a dot that orbits | the host says the AI is down, or the host link is down |

## Upper left: the network indicator

The upper-left corner (from x 4, so it keeps the 4 px edge margin, and left of the message row's text at x 12) is reserved for network state. Its source is the unit's own state: the polled Wi-Fi station info and the host link look (`maipai_reconnect_core.h` states), plus the pushed `self.speech.health` flags. No host round trip.

| Wi-Fi | Shows | Looks | When |
|---|---|---|---|
| Up, host and engines fine | Dot | green, 58% opacity (`MHS_DOT_OK_OPA`, patch `HS06`; the idle icons are 28%) | back to green only after 5 s of health |
| Up, trouble | Dot | orange, full opacity | link reconnecting or waiting, or an engine down, for 3 s |
| Up, no host link | Dot | red, full opacity | link look offline for 3 s |
| Gone, first 10 s | Wi-Fi icon | orange, bars rising one after another, full opacity | from the drop until it returns or 10 s pass |
| Gone, after 10 s | Wi-Fi icon, crossed | gray bars, red cross, full opacity | still gone |

Red is the one allowed use outside security alerts here: the dot's "no host link" and the crossed Wi-Fi icon, the owner's choice (2026-11-25). The strip on the right no longer draws its own Wi-Fi glyph. Not covered: the host brain being slow or erroring (the unit does not know it; only the link and the two speech engines).

A thin ring round the dot or the icon, in its color and opacity, means the host link runs over the private network (Tailscale): the URL the last connect used has a host in 100.64.0.0/10 or a `.ts.net` name (`mhs_url_is_tailnet`, recorded by `maipai_tailnet_route_url`, which every hub connect passes). No ring is the plain local network. The ring steps aside while a message is on the row.

## Event to icon

Each icon is set by the event that changes it, on the unit, before any host round trip. The event wakes the banner's LVGL timer (`lv_timer_ready`), so the icon is drawn on the next LVGL pass (a few ms), not at the timer's own 33 or 100 ms step. The read of the device state in every timer step stays as the slow fallback; the hold timers exist only to stop flicker or a stuck mark. Pure rules: `mhs_ev_apply`, `mhs_ev_merge`, `mhs_recent`, `mhs_net_step`, `mhs_dot_step`; tests feed the event sequences with no tick between.

| Icon | Event that sets it | Event that clears it | Hold or safety |
|---|---|---|---|
| Microphone listening | wake-word hit (`maipai_listen_wake`) and the status change to Listening | the next status that is not Listening | a wake that never reaches Listening lets go after 3 s |
| Speaker speaking | the status change to Speaking (playback start) | the next status that is not Speaking | a lost end event lets go after 60 s |
| Face | `self.banner.face_seen` and the unit's own detector report | none: it times out | 1.2 s after the last report |
| Camera | photo capture, host snapshot, a stream frame while a remote session is on | none: it times out | 1.2 s after the last use |
| Camera, face, microphone, speaker "cannot" | `maipai_privacy_bits` (mute, vision off, full quiet), a dance, `self.speech.health` | the same sources | read every timer step |
| Network indicator, link | `ShowStrip` and `HideStrip` (the host link look) | the next look | orange after 3 s, green after 5 s |
| Network indicator, Wi-Fi | `WIFI_EVENT_STA_DISCONNECTED` and `IP_EVENT_STA_GOT_IP` | the other one | connecting icon for 10 s, then crossed |
| Brain | `self.brain.state` from the host (`brain_state_push.py`): the turn's thinking cue, a tool call or fetch, or the AI down | the next report (idle) | the unit forgets a report after 30 s, the host repeats it every 10 s |
| Battery | none: read every 2 s (the unit has no battery-change event) | | the level changes over minutes; the low glyph is amber, pulsing under 10 percent (patch `HS05`) |

## What counts as camera use

Every frame has a purpose, and only two purposes are camera use (patch `HS07`, `mhs_cue_wanted`):

| Purpose | Who asks | Camera icon, lens flash, shutter click, pink ring |
|---|---|---|
| photo | a person or the AI asks for a picture: `self.camera.take_photo` without a purpose (what do you see, enrolment capture), `self.camera.snap_begin` | yes |
| view | a remote viewer watches: frames on the avatar stream while a remote session is on | yes, while the session lasts |
| detect | the host only looks for a face: ambient vision asks `self.camera.take_photo {purpose: "detect"}`; the avatar stream with no remote session; the unit's own face finder and face seek | never |

The face icon is lit by the host's face-seen push (`self.banner.face_seen`, `face_seen.py`, at most once a second, logged once when a face is first reported), not by a frame: yellow, held 1.2 s after the last report, no sound. The ring's face-seen look follows the same report. An unknown purpose is silent. Before HS07 the host's ambient looks used the photo tool, so each one flashed the lens and clicked the shutter every few seconds. There is no camera recording feature on this build; a recording path would be a view.

## One microphone indicator

Before HS02 the strip also held a red microphone glyph (patch `UI04`). The wake word raised it at once and only a later display status change cleared it, so a wake that never reached Listening (the channel did not open, the state was not Idle, a dance) left it on screen beside the hearing icon. It is removed. The hearing icon is recomputed from the device state every timer step, so nothing stays after a turn.

## When each state shows

| Icon | Shows "cannot" when | Why it is true |
|---|---|---|
| Hearing | mute or full quiet is on | the microphone chip is off (`maipai_privacy.h`) |
| Hearing | a dance runs | the servos are loud and the head must hold still while it listens (ML02), so the unit takes itself as deaf while it moves |
| Hearing | the speech-to-text engine is down | the host says so |
| Hearing | the link to the host is down | the engine runs on the host |
| Speaking | full quiet is on | the speaker is silent |
| Speaking | the output volume is 0 | nothing comes out |
| Speaking | the text-to-speech engine is down | the host says so |

Face and camera show "cannot" while vision is off or full quiet is on. Mute alone does not cross out the speaker: on this unit mute switches the microphone off and leaves the speaker on. Nothing is gated by charging today, so the charger is not read. Hearing shows "listening now" while the device state is Listening, and speaking shows "speaking now" while it is Speaking.

## Engine reports

`self.speech.health {stt, tts}`: the host sends it when the state changes and every 4 minutes while an engine is down. The unit keeps a report for 10 minutes, then assumes the engines work, so a host that went away cannot leave a stale cross. `check: true` changes nothing and returns `{stt, tts, hear, speak}`. The host probes `<address>/health` of the configured speech addresses every 10 seconds; built-in engines count as working.

## Proving it works

The host logs one INFO line from `maipai_body.speech_health_push` on every change of the engine state (`speech health changed: stt=DOWN tts=ok`) and on every push (`speech health pushed to <unit>: stt=... tts=... ok`, or `failed`, or `not sent ... no self.speech.health tool`).

The unit's value is read-only through the same tool: call `self.speech.health {"check": true}` and it answers `{ok, stt, tts, hear, speak}` without changing anything. `stt` and `tts` are what the host last reported (and still holds), `hear` and `speak` are what the icons show now.

## Where they hide

The icons step aside while a page, the control sheet, a game, a setup screen or the lock screen covers the top right corner, so they never draw over that screen's own buttons.

## Memory

About fifteen small LVGL objects and three lines, built once. No buffer, no image, no font. The memory gate (largest free internal block at or above 24,576 bytes) is checked at the next firmware build.

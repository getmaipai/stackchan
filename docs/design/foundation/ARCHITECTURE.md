# Firmware architecture: the one-page picture

Placement: unit firmware (design). Carries out [the approved decision](../firmware-foundation-decision-2026-11-23.md). Detail lives in the numbered notes of this folder; this file is the authority for system names, layers, owners and budgets. A note that needs a different name or number changes this file in the same commit. Diagram alone: [architecture.mmd](architecture.mmd).

```mermaid
flowchart TB
  subgraph L5["L5 Extras: one switch each, loaded on demand"]
    direction TB
    VIS["Vision<br/>camera, photo,<br/>face detect and seek"]
    GAMES["Games"]
    DANCE["Dance<br/>and music"]
    LOOKS["Extra kit faces,<br/>picture faces,<br/>overlays"]
    TRAVEL["Travel<br/>network"]
  end
  subgraph L4["L4 Face and screen"]
    direction TB
    ANIM["Animation engine<br/>tracks, timelines,<br/>layers, text zone"]
    SCREENS["Kit face, banner,<br/>control sheet, pages<br/>(data for the engine)"]
    CHAR["Character<br/>name, wake phrase, voice,<br/>look, behavior"]
  end
  subgraph L3["L3 Body"]
    direction TB
    subgraph MOTION["Motion: the one door to anything that moves"]
      direction LR
      SRC["Sources<br/>safe, user, dance, game,<br/>seek, pet, gesture,<br/>speak, idle"]
      ARB["Arbiter<br/>gates, one owner"]
      LIM["Limiter<br/>scale, hold, refuse"]
      SERVO["Servo driver"]
      ACT2["Reserved:<br/>a second actuator"]
      SRC --> ARB --> LIM --> SERVO
      LIM -.-> ACT2
    end
    SENSE["Body sense<br/>IMU, head touch, pickup,<br/>sensor sources"]
    TIMERS["Timers<br/>and alarms"]
  end
  subgraph L2["L2 Voice"]
    direction TB
    HEAR["Hearing<br/>mics, wake word, mute"]
    SPEECH["Speech<br/>speaker, reply audio,<br/>sounds"]
    TURN["Turn state<br/>idle, listening,<br/>thinking, speaking"]
  end
  subgraph L1["L1 Foundation: events from every layer go up on the bus"]
    direction TB
    BUS["Logging and<br/>event bus"]
    SAFE["Safeguards<br/>watchdogs, restart guard,<br/>safe mode, memory pressure"]
    STORE["Storage worker<br/>flash and settings"]
    POWER["Power<br/>battery, cable"]
    LIGHTS["Lights<br/>the ring"]
    DISP["Display and touch<br/>screen owner, covers,<br/>still face"]
    LINK["Link to the host"]
    UPD["Updater<br/>USB and wireless,<br/>trial, rollback"]
    NET["Network<br/>Wi-Fi, setup hotspot,<br/>travel path"]
    IDENT["Identity and pairing<br/>who I am, who I trust"]
    DIAG["Diagnostics<br/>self-checks, health,<br/>support bundle"]
    BLINK["Base link<br/>(reserved slot, off)"]
    BUS ~~~ DISP
    SAFE ~~~ LINK
    STORE ~~~ UPD
    POWER ~~~ NET
    NET ~~~ IDENT
    IDENT ~~~ DIAG
    LIGHTS ~~~ BLINK
  end
  subgraph L0["L0 Base: stock tree with the off list applied"]
    direction TB
    STOCK["Radio, network, audio and screen drivers, boot loader, two app slots"]
  end
  HOST(["Host program<br/>brain, settings, update source"])
  L5 -->|"timelines, head and light requests"| L4
  L4 -->|"motion::request, never a servo"| L3
  L3 -->|"reads the turn state, plays the ring"| L2
  L2 -->|"frames, cues, events"| L1
  L1 -->|"seam calls only"| L0
  L1 <-->|"frames and tool calls"| HOST
```

Read it bottom up; an arrow is a call. A system calls only systems in its own layer or below. Anything a lower layer must tell a higher one goes up as an event. Layer images are built with `CONFIG_MAIPAI_LAYER` (0 to 5) and the group switches of [00](00-overview-and-phases.md).

## Hard budgets

The robot has 168 KB of internal heap, 8 MB of PSRAM and a 5,177 KB app slot. Measured on today's full image: free internal RAM median 78 KB, lowest 33.8 KB; largest internal block lowest 21.5 KB against a 24 KB floor. The rows below are caps set from those totals. No row is measured per system yet; phase 2 measures each one, and after that a cap moves only with a written reason. A system without a row in `schema/memory-budget.json` fails the build. Internal RAM includes the task stack and the DMA part. CPU is percent of one core in the worst 10 seconds of a spoken turn.

| System | Layer | Switch (`CONFIG_MAIPAI_`) | Core, task, stack | Internal KB | DMA KB | PSRAM KB | Flash KB | CPU | Loaded |
|---|---|---|---|---|---|---|---|---|---|
| Base: radio, network, system tasks | 0 | none | both, stock tasks | 32 | 16 | 64 | 2,500 | 15 | always |
| Logging and event bus | 1 | `L1_FOUNDATION` | 1, `mp_bus`, 3 KB | 4 | 0 | 16 (dev ring adds 48) | 30 | 3 | always |
| Safeguards | 1 | `L1_FOUNDATION` | 1, no task (1 s timer posts to `mp_bus`) | 1 | 0 | 0 | 30 | 1 | always |
| Storage | 1 | `L1_FOUNDATION` | 1, `mp_store`, 4 KB internal | 5 | 4 | 16 | 20 | 2 | always |
| Power | 1 | `L1_FOUNDATION` | no task | 1 | 0 | 0 | 10 | 1 | always |
| Link to the host | 1 | `L1_FOUNDATION`, `LINK_PSK` | 0, stock receive and reconnect, 4 KB | 18 | 0 | 64 | 80 | 10 | always |
| Updater | 1 | `L1_FOUNDATION` | 0, on the link task | 6 | 0 | 64 | 40 | 30, no turn | on demand |
| Network (setup hotspot and Wi-Fi setup) | 1 | `L1_FOUNDATION`, `WIFI_PORTAL` | 0, setup task, 4 KB | 24 | 0 | 32 | 90 | 10 | setup only, freed after; the station and reconnect run on stock tasks |
| Identity and pairing | 1 | `L1_FOUNDATION` | no task | 1 | 0 | 0 | 20 | 0 | always (taken from the Link row, which stops holding the pairing record) |
| Diagnostics | 1 | `L1_FOUNDATION` | on `mp_bus`, no task | 0 | 0 | 0 | 20 | 1 | always; check table in flash, counters inside the Safeguards row |
| Character | 4 | `L4_FACE` | no task | 0 | 0 | 0 | 10 | 0 | always; strings and tables in flash, set into other systems once at boot |
| Display and touch | 1 | `L1_FOUNDATION` | 1, `mp_screen`, 8 KB | 13 | 4 | 160 | 60 | 15 | always |
| Lights | 1 | `L1_FOUNDATION` | no task (screen tick) | 1 | 0 | 0 | 10 | 2 | always |
| Hearing | 2 | `L2_VOICE` | 0, `audio_input`, 4 KB | 10 | 4 | 224 | 50 | 35 | always; stop word off |
| Speech | 2 | `L2_VOICE` | 0, `audio_output`, 4 KB; codec stack in PSRAM | 9 | 4 | 128 | 50 | 15 | always |
| Turn state | 2 | `L2_VOICE` | no task | 1 | 0 | 0 | 10 | 0 | always |
| Motion | 3 | `L3_BODY` | 1, `servo_step`, 3 KB | 4 | 0 | 0 | 50 | 5 | always |
| Body sense | 3 | `L3_BODY` | 1, `mp_body`, 5 KB (shared with timers) | 4 | 0 | 8 | 30 | 3 | always |
| Timers | 3 | `L3_BODY` | on `mp_body` | 2 | 0 | 0 | 40 | 1 | always |
| Animation and kit face | 4 | `L4_FACE` | on `mp_screen` | 2 | 0 | 400 | 250 | 15 | always; still screen costs no tick |
| Pages and control sheet | 4 | `PAGES` | on `mp_screen` | 3 | 0 | 0 | in animation | 2 | made on open, deleted on close |
| Overlays | 5 | `FX` | on `mp_screen` | 2 | 0 | 256 | 60 | 5 | on demand |
| Vision | 5 | `SYS_VISION`, `FACE_DETECT` | 1, `mp_work` | 4 photo, 8 detect | 0 | 384 | 110 | 20 | on demand, unloads when idle |
| Games | 5 | `GAMES` | 1, `mp_work` | 4 | 0 | 256 (the arena) | 170 | 10 | on demand |
| Dance and music | 5 | `MUSIC_DANCE` | on `servo_step` | 2 | 0 | 16 | 50 | 3 | on demand |
| Travel network | 5 | `TAILNET` | 0, own task | 18 | 0 | 32 | 120 | 5 | only when the home path fails |
| Base link (reserved) | 1 | `BASE_LINK` (n) | 0 | 4 | 0 | 8 | 30 | 2 | reserved, not built |
| Extra sensor sources (reserved) | 3 | `EXT_SENSORS` (n) | 1 | 2 | 0 | 16 | 10 | 3 | reserved, not built |

Totals the gate holds: always-on systems 108 KB of internal RAM (cap 110), an on-demand pool of 18 KB, and 40 KB that is never budgeted. DMA 32 KB, internal only, inside the internal column; no new DMA user, camera frames stay in PSRAM. PSRAM 2,144 KB of the 2,300 KB above the 6 MB floor. Flash 3,900 KB, the warning line of [40](40-updates-usb-and-ota.md) (hard line 4,141 KB). Floors: internal free median 40 KB and never under 24 KB, largest block 24 KB, every stack 1,500 bytes unused.

- **Cores.** Core 0 is sound and network: radio, link, mics, wake engine, codec, speaker. Core 1 is body and screen: screen owner, animation, servo step, body loop, bus, storage, camera. Every task of ours is pinned. The screen bus is set up from `mp_screen` so its interrupt runs on core 1 (crash A ran in that interrupt; check this in phase 0).
- **Shared pools, one of each.** The draw buffer (Display). The camera frame (Vision, lent by `vision::lease`). The mic capture ring (Hearing, read through taps). The 256 KB PSRAM arena for games and pack installs, one tenant, reset on exit. The 4 KB internal sector buffer (Storage). The 16 KB tool answer scratch (Link). The 32 slot event queue. One worker task `mp_work` with an 8 KB PSRAM stack runs every on-demand job, so extras bring no stack of their own; it never touches flash.
- **Boot order.** Core pools are taken once, in a fixed order, before the link connects: wake model, draw buffer, audio, then link.
- **Admission.** An on-demand system starts only through `guard::admit(row)`: the pool, the largest block and the CPU row must allow it. It never tries and sees. After `stop` memory is back at the baseline within 1 KB.
- **Memory pressure, dropped first to last.** Level 1 (free under 40 KB or block under 28 KB): nothing new is admitted; dev log ring and capture tools stop; idle pages close. Level 2 (free under 32 KB or block under 24 KB): running extras end in this order: overlays, games, dance and music, face detect then camera, extra kit animation (the face falls to the still frame), travel last. Level 3 (free under 24 KB, block under 16 KB, or a core allocation fails): finish the sentence, send `mem`, restart with reason `memory`. Never shed: safeguards, events, storage, link, updater, motion gates, timers, the privacy and listening cues.

## The systems

Each line: purpose and the state it alone owns; what goes in and out; what it must never do. Namespaces are C++; `mp_*` are the C seams.

- **Logging and event bus** (`log::`, `bus::`). The one way facts move up and out. Owns the event table `events.def`, the event queue, the dev log ring, boot id and sequence numbers.
  In: `bus::publish(kind, fields)` (never blocks, never allocates), `bus::subscribe(kind, fn)`. Out: callbacks on `mp_bus`; the host drains with `self.robot.get_events`; `boot`, `mem`. Never: run a subscriber on the publisher's task, write flash itself, log per audio frame, drawn frame or servo step. Detail: [60](60-logging-and-safeguards.md).
- **Safeguards** (`guard::`). Keeps the robot alive and reachable. Owns boot reason, panic and restart counters, device mode (setup, normal, updating, safe), the busy list, the pressure level, task beats.
  In: `guard::beat(task)`, `guard::busy(why)` and `guard::done(why)` from a turn, a game, a ring; `guard::may(action)`; `guard::admit(row)`; `system reboot`. Out: `boot`, `boot_core`, `safe_mode`, `pressure`, `self.system.crash_info`. Never: reach up to stop a feature (it publishes the level and each system sheds its own load), let an extra block the update path.
- **Storage** (`store::`). Owns the settings store, the asset pool directory, the write queue. Every settings key is declared once, in its owner's key table.
  In: `store::get`, `store::set`, `store::write_block`, `store::commit`. Out: `storage_saved`, `storage_failed`. Never: run on a PSRAM stack, write between wake and the end of the reply, let any other file call a flash or settings write.
- **Power** (`power::`). Owns battery percent, charging and cable flags (debounced), the low battery state. Out: `power::read()`, `power`, `low_battery`, `self.battery.get_status`.
  Never: decide what moves or dims (the limiter and Display read it), take "cable in" to mean "at a desk on wall power".
- **Link to the host** (`link::`). Owns the socket, the session, the link key, the reconnect schedule, the tool table.
  In: `link::send(frame)`, `link::add_tool(name, fn)` from each system's own file; frames `hello`, `tts`, `llm`, `system`, `notify`, `mcp`. Out: `hello`, `listen`, `abort`, `mcp`; `link_up`, `link_down`, `proof_rejected`. Never: act on a frame itself (it hands it to the owner), talk to anything but the paired host, assume it is the only link or the only radio user.
- **Updater** (`update::`, `mp_update_*`). Owns the update state, the trial record, the slot choice.
  In: `self.firmware.update {url, sha256, size, version}`; USB install; the trial verdict. Out: `firmware_update_*`; the update cover through `screen::post`. Never: take an unsigned or wrong-board image, start while `guard::may(update)` says busy, write flash except through Storage. Detail: [40](40-updates-usb-and-ota.md).
- **Network** (`net::`, `mp_setup_start`). Owns the Wi-Fi station, saved networks, the setup state machine and hotspot, the travel path and the reconnect policy. Link owns nothing about the radio.
  In: the cable reader, the setup page, `self.wifi.*`, `self.adoption.finish`. Out: `setup_state`, `wifi_up`, `wifi_down`; covers through `screen::post`; ring progress through `lights::claim`. Never: open the hotspot unless asked, keep memory after setup ends, show or log a password or key. Detail: [50](50-adoption-and-pairing.md), [90](90-system-and-component-model.md).
- **Identity and pairing** (`ident::`). Owns who the robot is (serial, name, install record `mp_prov`) and who it trusts (the pairing record, moved here from Link). Heartbeat and the live session stay in Link.
  In: `self.link.forget`, the pairing step of setup, `ident::trusted_host()`. Out: `paired`, `unpaired`; Link reads the key and keeps the session. Never: show or log a key, let another system write the pairing record.
- **Diagnostics** (`diag::`). Owns the list of self-checks, the health report and the support bundle. Each system registers its own checks the way it registers tools, so Diagnostics never calls up a layer.
  In: `diag::add_check(name, fn)`; `self.system.health`. Out: `health`; the bundle the host fetches. Never: call a higher layer, run a check that allocates over its row, run during a turn.
- **Character** (`character::`, layer 4). Owns who the robot is to a person: name, wake phrase, voice, face recipe, behavior map. It only calls down: the wake phrase to Hearing, the voice to Speech, the face to Animation.
  In: `schema/character.json`, `self.character.*`. Out: `character_changed`. Never: be called by a lower layer, hold audio or frames.
- **Display and touch** (`screen::`). One task does all drawing; it draws the covers and a still face itself, so adoption, update and safe mode show with layer 4 off. Owns the screen bus, the UI library, the draw buffer, the layer order, raw touch points, brightness.
  In: `screen::post(ScreenReq)` (16 slots, newest per channel wins), `self.screen.set_brightness`. Out: `touch_down`, `touch_up`, `touch_path`; the 20 ms tick. Never: let another task touch the bus or the UI library, keep a bus transaction on a stack that returns first, hold a second full-screen buffer.
- **Lights** (`lights::`). The ring shows state when the screen cannot. Owns the 12 pixels and the claim table: privacy and listening, setup and update, turn state, host color, animation.
  In: `lights::claim(slot, pattern)`, `lights::release(slot)`, `self.robot.set_led_color(s)`. Never: let a lower slot cover the privacy or listening cue.
- **Hearing** (`hear::`, `mp_wake_config`, `mp_voice_on_wake`). Owns the mics, the capture ring, the wake engine and its settings, mute, the pre-roll.
  In: `hear::set_mute`, `hear::open(ms)`, `hear::add_tap(reader)`, `self.audio.listen`, `self.privacy.set`. Out: `wake_seen`, `listen_ended`, `wake_selftest`; audio up through Link. Never: capture while muted, send audio outside a turn, allow a second reader of the mics. Detail: [70](70-voice-wake-and-listening.md).
- **Speech** (`speech::`). Owns the speaker, the play queue, volume, the sound policy.
  In: reply audio, `tts start`, `sentence_start`, `stop`, `notify`, `speech::play(sound, urgent)`, `self.audio.play_sound`, `self.audio_speaker.set_volume`. Out: `playback`, `sound_played`, mouth cues. Never: break the quiet policy except for an urgent ring, move the mouth itself.
- **Turn state** (`turn::`, `mp_turn_state_set`). Owns the one state (idle, listening, thinking, speaking), the turn id and who opened it.
  In: wake, `tts`, `system idle`, touch stop. Out: `turn::now()`, `turn_state`, frames `listen` and `abort`. Never: be copied into a second flag anywhere.
- **Motion** (`motion::`). The one door to the servos. A request passes, in order: gates (listening, open turn, carried, lock, quiet), the arbiter (one owner by priority: safe, user, dance, game, seek, pet, gesture, speak, idle), that source's rules, the limiter (carried, tilt, cable, battery), the servo clock. Owns the servos, the owner table, the gates, the limiter state, the budgets per source.
  In: `motion::request(Source, yaw10, pitch10, speed, hold_ms)`, `motion::release(Source)`, `self.robot.set_head_angles`, `self.robot.dance`, `self.motion.status`. Out: a verdict word per request, `motion_refused`. Never: let a file outside its folder write a servo, mix two sources in one step, pass a tilt outside the servo's safe range. Detail: [10](10-movement-system.md).
- **Body sense** (`sense::`). Owns IMU readings, the orientation band, the carried flag, head touch, the list of sensor sources.
  In: `sense::add_source(Source)`; a reading carries its age and the head pose at capture. Out: `sense::latest(kind)`, `orientation`, `lifted`, `carried`, `set_down`, `shake`, `head_touch`. Never: decide a reaction (subscribers do), use the compass for heading (turns use the gyro), treat a stale reading as good.
- **Timers** (`timers::`). Owns the timer and alarm list, saved through Storage, so a ring fires with the host off.
  In: `self.timer.*`, touch stop. Out: `timer_fired`, `timer_ended`, `timer_missed`, `speech::play(ring, urgent)`. Never: need the link to ring, draw its own countdown.
- **Animation** (`anim::`). Owns tracks, timelines, channels and the layer objects; a face, a kit, a banner, a page and a game board are data.
  In: `anim::play(timeline, channel)`, `anim::set(track, value)`, `llm emotion`, mouth cues. Out: `screen::post`, `lights::claim`, `motion::request(Source::gesture)`. Never: touch the screen bus, a servo or a pixel directly, make or delete an object while the face runs. Detail: [20](20-animation-system.md).
- **Vision** (`vision::`). Owns the camera, the frame buffer, the detect model while loaded, the camera cue.
  In: `vision::lease()` (one user at a time), `self.camera.take_photo`, `sense::` sources. Out: `camera`, `face_seen`; face seek asks `motion::request(Source::seek)`. Never: capture with the privacy switch on or the cue off, send a frame anywhere but the paired host, stay loaded when idle.
- **Other extras** (games, dance, extra faces, travel). Each is one folder and one switch, and owns only its own run state.
  Never: start without `guard::admit`, own a task `mp_work` could run, keep memory after `stop`.

## Rules that keep it manageable

1. **One owner per piece of state.** The lists above are the owners. Everyone else reads through the owner's functions or its events.
2. **Every servo command goes through `motion::request`.** The same holds for the screen bus (Display), flash and settings (Storage), the pixels (Lights), the mics (Hearing), the speaker (Speech), the camera (Vision) and the turn state.
3. **No system reaches up a layer.** A file includes only headers of its own layer or below. Up goes by event. When a lower layer needs something from a higher one, the higher one registers it: a busy reason, a tool, a timeline, a sensor source.
4. **Shared shapes for records.** A record that is stored or sent uses a shape from `schema/` or the vendored spec snapshot, with id, source and clock stamp. Before the clock is set it carries boot id and uptime. Tools are defined once in `schema/tools.json`, events once in `events.def`, budgets once in `schema/memory-budget.json`.
5. **A feature is added without patching a stock file.** New folder `firmware/src/<system>/` (foundation systems share `firmware/src/foundation/`; see Decisions) with `system.toml` (layer, switch, budget row, tools, events, keys), one public header, a pure-logic core in plain C with a host test, and the device file. The build makes the start table, the switch entries and the tool registration from `system.toml`; start walks the table in layer order. This ends the stacking on the switch, tools and display files.
6. **Seam patches only where stock code must call us:** the start hook, the off list, the servo write site, the device state change, the audio setup and wake handler, the link frame hand-off, the stock display hand-off, build glue. One patch per stock file, a call and no logic, Intent and Placement header, size cap from `scripts/seam-lint.py`. A larger change is a replaced stock file with its base commit recorded (display, eyes, mouth today); a new one needs the architect's verdict.
7. **A rule without a check does not count.** `scripts/check.sh` runs the servo door, screen owner, storage owner, event table, error-check ban, stack frame, seam lint, include-direction and budget-row checks.

## Reserved: mobile base and extra sensors

The owner will add a wheeled base with its own processor, and sensors on the head and the base (the design note "Mobile Stack-chan Base, Design" of 2026-11-22, kept outside this repo). Nothing of it is built or designed here. The architecture reserves:

- Two slots, off by default, with the `reserved` budget rows above: `baselink::` (layer 1, beside the host link) and extra `sense::` sources (layer 3).
- A transport interface, `baselink::Transport {send, on_frame, state}`, so a radio or a wire can carry the same frames.
- An actuator field in `motion::request` (head today). A second actuator passes the same gates and the same one-owner rule. A stop reported by an actuator's own processor always wins; the arbiter never overrides it. Only Motion may send it a move.
- Event names with the prefix `base_` in `events.def`, sent on the same bus and log.

The core must not assume: that the robot stays on one desk; that every motion source is the head servos; that a cable means wall power; that the head is the last line of safety for a part with its own processor; that every sensor sits on the body (one may pan with the head or report late from another processor); that the compass is usable; that the host link is the only user of the radio.

## Decisions

Owner decisions of 2026-11-23. Every note follows them.

1. **Screen owner in layer 1, animation engine in layer 4.** Setup, update and safe mode draw their covers and a still face with layer 4 off.
2. **Memory floors are the stricter set:** 40 KB median free internal RAM, never under 24 KB. Today's image fails it, so phase 2 frees memory first.
3. **Camera, photo and face seek are layer 5 extras on two switches** (`SYS_VISION`, `FACE_DETECT`). The foundation image has no camera.
4. **Mobile-base slots are reserved now:** about one day in phase 3, 0 bytes while off. Nothing of the base is built before phase 4 ends.
5. **Memory split kept:** 110 KB always on, 18 KB on demand, 40 KB never used. Travel runs alone, trimmed to 18 KB.

Source folder rule: foundation (layer 1) code lives in `firmware/src/foundation/`; every other system lives in `firmware/src/<system>/` (for example `firmware/src/motion/`). The layer is a field in `system.toml`, not a folder level.

## How the detail notes depend on each other

- [05](05-feature-list-and-stock-disables.md) defines layer 0 and feeds every switch row. [60](60-logging-and-safeguards.md) is under everything: events, floors, safe mode, the check scripts.
- [90](90-system-and-component-model.md) holds the system and component record (schema `maipai.systems/1`, example `systems.example.json`). [40](40-updates-usb-and-ota.md) needs 60 and Storage. [50](50-adoption-and-pairing.md) needs 40, Link and the covers of Display. [70](70-voice-wake-and-listening.md) needs 60 and Link, and gives the turn state to 10.
- [10](10-movement-system.md) needs 70 (gates), 60 (task beats) and Power. [20](20-animation-system.md) needs 10 and the screen owner. [80](80-test-and-bench-strategy.md) reads every gate and the budget table here. [00](00-overview-and-phases.md) orders them all.
- Write order: 05 and 60, then 40, 50 and 70, then 10, then 20, with 80 last.
- No note yet for: storage worker, screen owner (split between 20 and 60, owner in layer 1), lights, power, link, vision. Slot 30 is free.
- Settled by the Decisions above: one source folder rule; turn state is layer 2 in every note; covers are drawn by the layer 1 screen owner; the 40 KB median and 24 KB floors bind everywhere. Still to settle in the notes: 60 queues events to the host only, the on-robot `bus::subscribe` is new here.

# How the robot works: the map

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Read this before you answer any question about how something on the robot works. It is the one entry point. Each area has one page: what it does, its pieces (owner, files, status, the read-only proof on the robot), known gaps, what is unproven, and then what the code itself says (tools, switches, settings keys, files and patches).

1. Find the area below and read its page. Answer from the page and the files it names.
2. If the page does not hold the answer, read the code it points at, then add the fact to the area in the manifest in the same change.
3. Never say "probably". A claim you did not read in the code or measure on the robot goes in `unproven`, with the one check that decides it.
4. A patch says what it meant. The replayed firmware tree says what the code does now. Later patches delete things (SF239 deleted the avatar's drawn eyes and mouth), so read the tree.
5. Component ids (`anim.bigeye`) come from the same manifest, `docs/design/foundation/systems.json`. Its system pages are in `docs/dev/systems/`.

## Areas

| Area | What it answers | Status | Patches | Unit tools | Unproven |
|---|---|---|---|---|---|
| [Wake word and audio front end](how-it-works/wake-and-audio.md) | mics, echo cancel, wake model, how listening starts and ends | partial | 34 | 10 | 5 |
| [Voice turn pipeline](how-it-works/voice-turn.md) | one spoken turn: speech to text, routing, local commands, speech out | partial | 9 | 4 | 3 |
| [Dance and music](how-it-works/dance.md) | how a dance starts, its steps, every way it stops | partial | 14 | 8 | 3 |
| [Head and servo motion](how-it-works/head-motion.md) | who may move the head, the gates, battery and charging rules | partial | 19 | 11 | 2 |
| [Face and animation](how-it-works/face-and-animation.md) | what draws each face state, parts, recipes, dance faces | partial | 121 | 16 | 3 |
| [Touch and sensors](how-it-works/touch-and-sensors.md) | glass, head strip, motion sensor, camera, face detection | partial | 37 | 15 | 3 |
| [Lights and screen notices](how-it-works/lights-and-notices.md) | LEDs, banner, covers, lock screen, low battery notice | partial | 40 | 19 | 3 |
| [Battery and charging](how-it-works/battery-and-charging.md) | how the level is read, thresholds, what low battery does | shipped | 6 | 5 | 2 |
| [Power and boot](how-it-works/power-and-boot.md) | boot order, reset reason, boot count, safe mode, watchdogs | partial | 23 | 2 | 3 |
| [Networking and pairing](how-it-works/network-and-pairing.md) | Wi-Fi, setup, the link to the host, identity and pairing | partial | 97 | 21 | 3 |
| [Diagnostics and logs](how-it-works/diagnostics.md) | diag checks, the log ring, `wake_seen`, `move_src` | partial | 11 | 3 | 3 |
| [Firmware build and patch order](how-it-works/firmware-build.md) | bases, `ORDER`, build kinds, the build number | shipped | 11 | 0 | 2 |
| [Updates and flashing rules](how-it-works/ota-and-flashing.md) | signed updates, the dev update path, why USB flashing is risky | shipped | 22 | 2 | 3 |
| [Host program, lab host and dashboard](how-it-works/host.md) | entry points, the lab host and its tool list, settings pages | shipped | 0 | 0 | 2 |
| [Packages and the memory gate](how-it-works/packages-and-memory.md) | optional packages, assets, the memory numbers each step must pass | partial | 29 | 20 | 3 |
| [Tests and how to prove a change](how-it-works/tests-and-proof.md) | `verify.sh`, the virtual unit, what counts as proven | partial | 18 | 19 | 3 |
| [Games and swipe pages](how-it-works/games-and-pages.md) | games, the game screen, swipe pages, the control sheet | shipped | 94 | 30 | 2 |
| [Character and behavior](how-it-works/character-and-behavior.md) | the character record, moods, reactions, idle habits, language packs | partial | 22 | 8 | 2 |
| [Timers, clock and sounds](how-it-works/timers-and-sounds.md) | timers, alarms, the clock face, sound cues | shipped | 38 | 23 | 2 |

Counted from the code: 645 patches in `firmware/patches/ORDER`, 216 unit tools, 5 self-checks, 71 build switches, 31 settings keys, 56 face recipes, 16 build kinds.

Status words: `shipped` is in the final firmware tree or the host and reachable in the shipped image. `partial` is built with a named piece missing or off. `design` is docs only.

## How to read the robot without changing it

One command prints, for every area, its status, its patch count and what the robot says right now. It talks to the lab host on this computer (port 9782), which passes tool calls to the bench robot.

```
stackchan map
```

It calls only these tools, which change nothing: `self.version.get`, `self.character.status`, `self.motion.status`, `self.privacy.get`, `self.audio.sound_info`, `self.system.crash_info`.

The lab host also passes tools that change the robot (`self.system.restart`, `self.system.reset`, `self.privacy.set`, `self.character.set`, the `self.bench.` and `self.dance.` families). Never call those to answer a question.

## Measured on the bench robot, 2026-11-25 (builds 12524 and 12527)

| Read | Answer |
|---|---|
| `self.version.get` | `fw_build` 12524, `version` 1.6.2-maipai.1, `image_kind` nofont, `slot` ota_0, `reset_reason` software, `internal_free` 54807, `internal_min` 33484, `internal_big` 25600, `psram_free` 6635944 |
| `self.character.status` | `mode` kit, `recipe` bigeyes, `ids` 17,0,13, `layers_live` true, `layers_bytes` 0, `frames_ready` 39 of 39, `kit_version` 12, `motion_level` normal; `emotion` 5 (sleepy) on the first read, 0 on the second |
| `self.motion.status` | `state` free, `usb` true, `carried` false, `battery` 59, `battery_band` none, `scale` 100, `dance_max` 4, `refused_count` 4, `limited_count` 8 |
| `self.privacy.get` | `muted` 0, `vision_off` 0, `quiet` 0, `mic_off` 0, `mute_source` boot |
| `self.audio.sound_info` | `enabled` 1, `volume_now` 70, `clips_present` 16 of 16, `quiet_now` false |
| `self.system.crash_info` | `crash` null |
| `self.screen.record_status` | "Unknown tool": the nofont image has no screen recorder, so no screen picture can be read from this image |
| `stackchan map`, later the same day | `fw_build` 12527 (built Nov 25 2026 14:07:53): another session loaded a newer image. Face: `emotion` 5 (sleepy), `recipe` bigeyes, `layers_live` true, `layers_bytes` 0, `frames_ready` 39 of 39; probes say SF246 and SF229 are in the image. `battery` 98, `usb` true, `crash` null |

The robot moved from build 12524 to build 12527 during the day. The face reads are the same on both. `main` can be newer than the image on the robot: a fact about a patch that landed after the image was built is true of the code and UNPROVEN on the robot. `stackchan map` prints the build, and a probe says whether a patch is in the image when one of its status fields can prove it.

## Earlier docs this map found wrong

- "The stock avatar draws the face": no. SF239 deleted its drawing; the kit face draws every state ([face page](how-it-works/face-and-animation.md)).
- `10-movement-system.md`: the motion arbiter is mostly unwired. The device calls only `marb_allow` ([head motion](how-it-works/head-motion.md)).
- `70-voice-wake-and-listening.md` names switches, seams and a tool that are not in the firmware tree ([wake](how-it-works/wake-and-audio.md)).
- `AGENTS.md` and the `verify.sh` header say `verify.sh fw` replays the patches and builds. The code builds nothing ([tests](how-it-works/tests-and-proof.md)).
- `CODEMAP.md` gives 8052 as the dashboard port. `config.py` makes that the coding companion's port; the page server defaults to 8051 ([host](how-it-works/host.md)).
- `50-adoption-and-pairing.md`, `40-updates-usb-and-ota.md` and `60-logging-and-safeguards.md` each name fields or events that do not exist ([network](how-it-works/network-and-pairing.md), [updates](how-it-works/ota-and-flashing.md), [diagnostics](how-it-works/diagnostics.md)).

## Keeping it true

- The pages are generated. `scripts/repo-map.py` runs `scripts/gen-how-it-works.py`, so the pre-commit hook and `scripts/land.sh` rebuild them with the other indexes.
- `bash scripts/check.sh` runs `python3 scripts/gen-how-it-works.py --check`. It fails when a page differs from a fresh run, when a patch, a tool or a settings key has no owning area, when two areas claim one patch, and when an area names a file, a tool, a system or a component that is gone.
- A new patch adds its id to the `patches` of its area in the manifest. The tools, switches, files and checks of that patch then show up on the page by themselves.
- Hand-written text is only the `notes`, `pieces`, `gaps` and `unproven` of an area. The patch lists were sorted from each patch's `# Intent:` line on 2026-11-25; when a patch sits in the wrong area, move its id.
- `python3 scripts/gen-how-it-works.py --check --tree <replayed tree>` also checks every `fw:` path and line number against real firmware files.

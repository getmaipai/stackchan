# Unassigned findings

Generated from `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. Each row is a piece of the robot that no system owns yet. Nothing here was guessed into a system: the owner decides, then the row moves into a component.

## Listed in the manifest

| What | Where | Why it is not placed |
|---|---|---|
| self.version.get | `U05-version-screen.patch` | reports build, memory and version; could be ident, update or diag. |
| self.adoption.finish | `SF147-three-setup-screens.patch` | ARCHITECTURE lists it as a Network input and the pairing step belongs to ident; net did not claim it. |
| self.system.park_camera | `SF207-park-camera-tool.patch` | camera reset before restart; looks like vision, not guard. |
| self.system.show_cover | `SF235-adoption-cover.patch` | a screen cover; screen system. |
| self.bench.setup_state | `SF155-computer-on-the-port.patch` | setup state probe; net or ident. |
| self.bench.inject, self.bench.noise | `L06-bench-latency-trace.patch` | latency trace bench; hear or turn. |
| self.brain.set_route, self.brain.status | `SF98-leave-hosted-and-brain-route.patch` | the brain route lives with the pairing and link, but ARCHITECTURE gives no owner. |
| self.remote.action, history, say, say_status, session | `TB05-visible-remote-control.patch` | remote control over the link; host/maipai_body/remote_trust.py and unit_remote.py. No system named for it. |
| self.time.get_source, set_source, status and self.clock.* | `SF135, U03` | time source and zone; no clock system in the manifest. |
| self.firmware.update | `159-wireless-update-from-paired-host.patch` | update system, not mine. |
| host/maipai_body/tailnet_seal.py, tailnet_address.py, tailnet_devices.py: sealed travel key uses K; net.travel owns the tools, so the host half belongs to net or link. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/remote_trust.py: trust boundary for remote control, no owner. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/host_address.py, discovery_advert.py: host address for the Home address field; could be link.host_discovery. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/chaos.py | `settings token` | not placed. |
| Firmware safe mode, busy list, admission, task beats, storage worker, memory report: designed only | `ARCHITECTURE and doc 60` | , no code, so those components are status designed with empty tests. |
| scripts/fw-coredump.py, scripts/fw-power-run.py: scripts covered through tests only. | `see note` | no owner named in the design; needs the owner to decide |
| self.system.crash_info | `SF200` | , self.system.restart (SF226), self.system.park_camera (SF207): look like guard or vision; not mine. |
| self.logs.read | `FM07` | bus (dev log ring). |
| self.adoption.finish | `SF147` | net or ident (the ARCHITECTURE lists it under the setup network row). |
| self.link.forget, self.link.set_encrypted: ident or link | `user_only` | . |
| self.listen.test | `TB01 listening cues` | could be hear, turn or lights; unclear which owns the cue. |
| self.face.mouth_cues, self.face.mouth_test | `SF10, SF247` | mouth cues are animation, but Speech emits them; unclear. |
| self.bench.say_test, self.bench.barge_test | `SF34, SF42` | bench probes of speech and barge-in; no bench component exists yet. |
| All other self.bench.* probes | `heap_info, heap_trace, i2c_scan, power_probe, link_selftest and the rest` | not placed; need a dev-tools home (diag is a guess, not proved). |
| self.power.keep_awake | `074` | , self.battery.*: power. |
| self.page.*, self.pages.* | `P13` | pages and control sheet row, no system id in the manifest; screen is a guess. |
| self.lock.* | `LK02` | no lock system in the manifest. |
| self.reaction.*, self.mood.test, self.prefs.*, self.brain.*, self.remote.*, self.pantry.*, self.qa.*, self.time.*, self.clock.*: other systems. | `see note` | no owner named in the design; needs the owner to decide |
| commons/bot-host/src/maipai_bot_host/speech/barge.py, tests test_speech_barge.py, test_bargein_tts.py, test_bargein_playback.py, test_barge_marks.py: stop word over playback; hear, speech or turn. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/bodies/stackchan/announce.py | `test_stackchan_announce.py` | , repeat.py (test_stackchan_repeat.py), error_line.py: hub announcements and canned lines; speech or character. |
| host/tests/test_boot_diagnostic_lines.py | `patch SF182, boot and websocket warning lines` | bus or guard. |
| host/tests/test_crash_dump_any_reset.py, test_fw_coredump_summary.py: guard. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/screen_capture.py, screen_record.py are placed via tests only | `screen.capture, screen.record` | ; host side not given its own component. |
| speech/wake.py, kws.py, capture.py, stt_stream.py: hear. | `see note` | no owner named in the design; needs the owner to decide |
| screen: pages P11-P13 | `pages_table.json` | , games screens, sheet, quick settings: no system id yet. |
| diag.checks and diag.bundle have no code or tool yet | `self.system.health is not in schema/tools.json` | ; status designed. |
| self.reaction.get_table, set_table, reset, test | `U02-word-reactions.patch` | word and touch reactions. Fits character.behavior (sense must not decide reactions). |
| self.mood.test | `M01-mood-from-care.patch` | character.behavior. |
| self.filler.play, self.filler.status | `TB03-while-it-thinks-filler.patch` | filler sounds while thinking; speech or turn. |
| self.audio.hourly_chime | `T02-hourly-chime-quiet-hours.patch` | time-of-day chime; speech or a clock owner. |
| self.clock.*, self.time.* | `U03, SF135` | time source and zone; no owner among my systems (timers read the clock). |
| self.robot.get_events | `021-device-events-tool.patch` | device event feed; bus. |
| self.robot.set_idle_motion | `037-idle-motion-tool.patch` | motion or character.behavior. |
| self.motion.calibrate_level, self.motion.force | `ML01` | motion. |
| self.pack.begin/commit/data/remove/status | `TB02-pack-loader-and-flash-cache.patch` | and self.assets.* (SF90): one shared loader for looks, languages, fillers, sounds, dances and games (host/maipai_body/packs.py). Belongs to store or an assets owner, not to looks or games alone. |
| self.pantry.* | `SF93, SF94` | content shelves (jokes, riddles, trivia) read by the question screens. Games adjacent, but design says asset store; docs/design/content-pantry.md. |
| self.screen.record_begin/piece/end/status | `SF247` | , self.screen.capture_* (SF177), self.screen.get_level, bench_touch (W01): screen. |
| self.system.show_cover | `SF235` | , self.bench.* others: screen, diag, power. |
| self.power.keep_awake, self.battery.*: power. | `see note` | no owner named in the design; needs the owner to decide |
| maipai_bot_host/presence/touch.py | `antenna touch, Reachy` | could be sense.head_touch for reachy; left out because it is a presence module with no test named for it. |
| maipai_bot_host/presence/carry_reaction.py, bodies/stackchan/reactions.py, bodies/stackchan/orientation.py, unit_behaviors.py: reactions to touch, shake, lift. Character.behavior, not sense. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/presence/auto_dance.py | `policy for starting a dance` | no test file found by name; could join dance.host_music. |
| host/maipai_body/presence/night.py, sleep_auto.py, power.py, thermal.py: sleep, night and thermal policy; power or character.behavior. | `see note` | no owner named in the design; needs the owner to decide |
| maipai_bot_host/initiative/alarm.py: the hub safety alarm | `not a timer` | ; initiative or speech. |
| maipai_bot_host/indicator/looks.py: LED ring looks; lights. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/picture_faces.py, picture_faces_page.py, picture_look_pack.py: picture faces were removed by SF209 | `firmware/patches/SF209-remove-picface-decor-style-assets.patch` | . Tests test_picture_faces.py, test_picture_look_pack.py, test_picture_memory.py still exist. Not placed; decide whether to delete. |
| maipai_bot_host/vision/live_view.py, unit_look.py: dev-only live view; diag. | `see note` | no owner named in the design; needs the owner to decide |
| host/maipai_body/bodies/stackchan/face_vocabulary.py, expression_map.py, meeting_faces.py, sleep_z.py: face names for a cue; could be character.behavior or anim.expression. | `see note` | no owner named in the design; needs the owner to decide |
| Tools names listed in anim.pages | `self.page.*, self.pages.*` | and anim.banner (self.banner.*) could be claimed by the screen system's owner too; I placed them in anim because the architecture table lists pages and the banner under Animation. |

## Firmware tools no component lists (41)

- `self.adoption.finish`
- `self.bench.barge_test`
- `self.bench.firstrun`
- `self.bench.firstrun_loop`
- `self.bench.i2c_scan`
- `self.bench.ir_rx`
- `self.bench.ir_tx`
- `self.bench.nfc_probe`
- `self.bench.setup_state`
- `self.brain.set_route`
- `self.brain.status`
- `self.clock.get`
- `self.clock.set`
- `self.clock.set_zone`
- `self.clock.zones`
- `self.listen.test`
- `self.lock.bench_key`
- `self.lock.bench_touch`
- `self.lock.clear`
- `self.lock.config`
- `self.lock.now`
- `self.lock.set`
- `self.lock.status`
- `self.motion.force`
- `self.pack.begin`
- `self.pack.commit`
- `self.pack.data`
- `self.pack.remove`
- `self.pack.status`
- `self.pantry.deny`
- `self.pantry.heard`
- `self.pantry.status`
- `self.remote.action`
- `self.remote.history`
- `self.remote.say`
- `self.remote.say_status`
- `self.remote.session`
- `self.robot.set_idle_motion`
- `self.time.get_source`
- `self.time.set_source`
- `self.time.status`

## Firmware switches no system names (17)

- `CONFIG_MAIPAI_BANNER_ROW`
- `CONFIG_MAIPAI_BENCH_IR`
- `CONFIG_MAIPAI_BENCH_IR_TX`
- `CONFIG_MAIPAI_CLOUDTEST`
- `CONFIG_MAIPAI_FACE_DECOR`
- `CONFIG_MAIPAI_FACE_PACKS`
- `CONFIG_MAIPAI_LOCK`
- `CONFIG_MAIPAI_OPUS_STACK_PSRAM`
- `CONFIG_MAIPAI_PANTRY`
- `CONFIG_MAIPAI_PARTITION_EXTRA_ASSETS`
- `CONFIG_MAIPAI_PARTITION_TEXT_FONT`
- `CONFIG_MAIPAI_PICTURE_FACES`
- `CONFIG_MAIPAI_RESET_ON_DEVICE`
- `CONFIG_MAIPAI_SERIAL_TOOLS`
- `CONFIG_MAIPAI_TALK_OVER`
- `CONFIG_MAIPAI_TALK_OVER_AEC`
- `CONFIG_MAIPAI_TZ`

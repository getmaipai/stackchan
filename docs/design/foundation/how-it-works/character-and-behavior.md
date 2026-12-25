# How it works: Character and behavior

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `character-and-behavior`. Systems: `character`. Status: partial. Checked against the code of 2026-11-25.

A character is one small file: name, language, persona text, voice settings and a face recipe name. The host keeps six built-in characters and the person's own copies, checks each against `schema/character.json`, and sends what the brain route allows. Own model: face, language, persona, speed, pitch, voice. Home: face and language only. Hosted vendor: face and screen language only. The unit receives the face through `self.character.set`. Behavior on the unit is small: a care mood from head pets, a table of word reactions, and offline lines from a pantry. On the host, idle and presence policies decide breathing, sleep and a gesture greeting. The unit never gets persona text.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Character record: id, name, lang, persona (480 chars), face recipe, voice, wake; under 1,024 bytes | `character.identity` | `schema/character.json`, `host/maipai_body/characters_store.py:245`, `host/maipai_body/characters/`, `host/tests/test_characters.py` | shipped | none on the unit: the host holds the record. Host side: `host/tests/test_character_store.py`. |
| Face on the unit: `self.character.set` takes 13 part ids and 17 colors, composes 12 frames; `status` reports state, pose, recipe | `character.look` | `fw:main/hal/maipai_kit.cc:526`, `fw:main/hal/maipai_kit.cc:564`, `fw:main/hal/maipai_kit.cc:619` | shipped | `self.character.status` fields `state`, `mode`, `frames_ready`, `recipe`, `source`. |
| Persona and voice by route (`ROUTE_SENT`, `ROUTE_EDIT`) | `character.personality` | `host/maipai_body/characters_store.py:40`, `host/maipai_body/characters_store.py:389`, `host/maipai_body/settings_ui_p_characters.py`, `host/tests/test_character_voice.py` | shipped | none on the unit: persona stays on the host. |
| Care mood: care 0 to 100, head pet adds 4 (12 a day, 20 s apart), a missed day takes 12; level low, ok or high | `character.behavior` | `fw:main/hal/maipai_mood_core.h:19`, `fw:main/hal/maipai_mood.cc:156`, `host/tests/firmware/mood_core_test.c` | shipped | none read-only: `self.mood.get` is not on the lab host list. |
| Word reactions (U02): table of up to 40 phrases to a face, a sound and a dance; `self.reaction.get_table`, `set_table`, `reset`, `test` | `character.behavior` | `fw:main/hal/maipai_react_core.h:19`, `fw:main/hal/maipai_react.cc:175`, `host/maipai_body/unit_extras.py:450`, `host/tests/firmware/react_core_test.c`, `host/tests/test_stackchan_reactions.py` | shipped | none read-only: `self.reaction.get_table` is not on the lab host list. |
| Reaction table of events (BH01): 5 rows for listen, think, speak, head touch, low battery | `character.behavior` | `fw:main/hal/maipai_reaction_core.h:14`, `host/tests/firmware/reaction_core_test.c` | design | none: no firmware file includes the header. |
| Idle habits and presence: breathing and micro-poses, sleep when dark and quiet, quiet hours, arbitration | `character.behavior` | `maipai_bot_host/expression/idle.py`, `maipai_bot_host/presence/sleep_auto.py`, `host/maipai_body/presence/night.py`, `maipai_bot_host/presence/arbitration.py`, `bot-bot-host/tests/test_idle.py`, `host/tests/test_sleep_auto.py` | shipped | none on the unit: host policy; the visible result is the face, see Face drawing below. |
| Greeting: a happy face and a nod when a face returns after a long absence; no spoken greeting | `character.behavior` | `host/maipai_body/app.py:1744`, `host/maipai_body/bodies/stackchan/presence_watch.py:159` | shipped | none on the unit: host log line `StackChan greeting: someone came into view after a long while`. |
| Offline lines: canned pantry lines per situation (greeting_morning, goodnight, touch_head, and more) | `character.behavior` | `fw:main/hal/maipai_lines.cc:72`, `fw:main/hal/maipai_lines_core.h`, `fw:main/hal/maipai_pantry.cc:197` | partial | none read-only: `self.lines.say` exists only in bench or serial-tool builds. |
| Language and phrase packs: screen words and 16 offline phrases per voice and language | `character.personality` | `host/maipai_body/language_packs.py`, `host/maipai_body/phrase_packs.py`, `fw:main/hal/maipai_phrasepack.cc`, `host/tests/test_packs_languages_phrases.py` | shipped | `self.audio.sound_info` field `pack_clips`. |
| Face drawing: see face-and-animation.md | `anim` | `docs/design/foundation/how-it-works/face-and-animation.md` | see that page | see that page |

## Known gaps

- `docs/dev/systems/character.md` lists the reaction table as `self.reaction.*` tools. The tools use the word-reaction table (`fw:main/hal/maipai_react_core.h`). The BH01 event table in `fw:main/hal/maipai_reaction_core.h` has no caller in the firmware tree.
- The same doc marks `character.identity` as built and the system as an idea. `self.character.set` takes a face recipe, not the identity record: the unit has no persona or id field (`fw:main/hal/maipai_kit.cc:526`).
- `self.character.pose`, `self.mood.test` and the `self.lines.say` helper are for development; a production image may lack them (`fw:main/hal/maipai_kit.cc:602`, `fw:main/hal/maipai_lines.cc:71`).
- Character memory (`character.memory`) has no code: it is an idea in `docs/dev/systems/character.md`.

## Unproven

- UNPROVEN: the firmware reads the care mood and shows the sad or happy resting face in image 12524. Deciding check: `self.logs.read` line tagged `MAIPAI-MOOD`, or call `self.mood.get` and expect `{ok,care,level}`.
- UNPROVEN: where the host sends `self.reaction.set_table`. Deciding check: `grep -n "reaction.set_table" host/maipai_body/unit_extras.py host/maipai_body/settings_sim.py`.

## From the code

Everything below is read from the code on each run.

Unit tools (8): `self.audio.offline_phrase`, `self.lines.say`, `self.mood.get`, `self.mood.test`, `self.reaction.get_table`, `self.reaction.reset`, `self.reaction.set_table`, `self.reaction.test`.

Build switches its patches add (4): `CONFIG_MAIPAI_MOOD`, `CONFIG_MAIPAI_OFFLINE_MUMBLE`, `CONFIG_MAIPAI_OFFLINE_PHRASES_EMBED`, `CONFIG_MAIPAI_REACT`.

Settings keys (4): `robot.rest.drowsy_after_s`, `robot.rest.asleep_after_s`, `robot.rest.night_drowsy_after_s`, `robot.rest.night_asleep_after_s`.

Firmware files its patches touch (51; the number is how many patches): `firmware/main/hal/maipai_firstrun.cc` (7), `firmware/main/Kconfig.projbuild` (5), `firmware/main/hal/maipai_firstrun_core.h` (5), `firmware/main/hal/board/stackchan_display.cc` (3), `firmware/main/hal/hal_mcp.cpp` (3), `firmware/main/hal/maipai_daily.cc` (3), `firmware/main/hal/maipai_firstrun_wire.cc` (3), `firmware/main/hal/maipai_mood.cc` (3), `firmware/main/hal/maipai_sounds.cc` (3), `firmware/main/CMakeLists.txt` (2), `firmware/main/hal/board/hal_bridge.h` (2), `firmware/main/hal/board/stackchan_display.h` (2), `firmware/main/hal/maipai_face.cc` (2), `firmware/main/hal/maipai_firstrun.h` (2), `firmware/main/hal/maipai_lines.cc` (2), `firmware/main/hal/maipai_mood_core.h` (2), `firmware/xiaozhi-esp32/main/application.cc` (2), `firmware/xiaozhi-esp32/main/protocols/websocket_protocol.cc` (2), `firmware/main/hal/hal.cpp` (1), `firmware/main/hal/maipai_face.h` (1) and 31 more.

## Patches

22 of 648 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `M01` | M01-mood-from-care | Kconfig.projbuild, hal_bridge.h, stackchan_display.cc, stackchan_display.h and 5 more |
| patch `U02` | U02-word-reactions | Kconfig.projbuild, hal_bridge.h, stackchan_display.cc, stackchan_display.h and 5 more |
| patch `V02` | V02-offline-phrases | CMakeLists.txt, Kconfig.projbuild, maipai_daily.cc, maipai_sounds.cc and 3 more |
| patch `M01` | M01-memory-line-stack-margins | system_info.cc |
| patch `K11` | K11-language-pack-screen-words | maipai_face.cc, maipai_face_clock_core.h, maipai_face_timers_core.h, maipai_lang.cc and 2 more |
| patch `K12` | K12-offline-phrases-pack | CMakeLists.txt, Kconfig.projbuild, maipai_phrasepack.cc, maipai_phrasepack.h and 2 more |
| patch `UX05a` | UX05a-first-run-core | maipai_firstrun_core.h |
| patch `UX05b` | UX05b-first-run-screens | maipai_firstrun.cc, maipai_firstrun.h |
| patch `UX08` | UX08-first-run-is-a-screen | maipai_firstrun.cc, maipai_screens_core.h |
| patch `SF09` | SF09-first-run-wiring | hal.cpp, maipai_face.cc, maipai_face.h, maipai_firstrun_wire.cc and 1 more |
| patch `UX11` | UX11-first-run-name-stackchan-first | maipai_firstrun.cc, maipai_firstrun_core.h |
| patch `UX12` | UX12-first-run-skip-brain-question-and-next-steps | maipai_firstrun.cc, maipai_firstrun.h, maipai_firstrun_core.h, maipai_firstrun_wire.cc |
| patch `UX16` | UX16-offline-mumble-core | maipai_mumble_core.h |
| patch `SF87` | SF87-offline-mumble-on-the-unit | Kconfig.projbuild, maipai_facefx.cc, maipai_mumble.cc, maipai_mumble.h and 6 more |
| patch `UX13d` | UX13d-first-run-at-finger-size | maipai_firstrun.cc, maipai_firstrun_core.h |
| patch `UX19` | UX19-brain-two-equal-routes | maipai_firstrun.cc, maipai_firstrun_core.h |
| patch `UX19b` | UX19b-first-run-lines-that-fit | maipai_firstrun.cc |
| patch `SF112` | SF112-first-run-choice-sets-the-brain-route | maipai_firstrun_wire.cc |
| patch `SF114` | SF114-offline-lines-reader | stackchan_display.cc, hal_mcp.cpp, maipai_daily.cc, maipai_lines.cc and 7 more |
| patch `SF127` | SF127-offline-lines-state-and-reason | maipai_lines.cc |
| patch `BH01` | BH01-reaction-table-core | maipai_reaction_core.h |
| patch `MC01` | MC01-mood-care-from-talk | maipai_mood.cc, maipai_mood_core.h |

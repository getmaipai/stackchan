# How it works: Face and animation

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `face-and-animation`. Systems: `anim`, `looks`. Status: partial. Checked against the code of 2026-11-25 and read from the bench robot on builds 12524 and 12527.

One file owns the face: `maipai_kitface.cc`. The stock drawn face is gone (patch SF239). The stock avatar that remains holds numbers and draws only the speech bubble. On each tick the kit face reads the state (emotion, speaking, listening, thinking, a held word, the privacy bits) and picks one of three draw paths. The live path draws the Big eyes face as shapes on every screen refresh. The sprite path moves part pictures from the pack with springs. The whole-frame path shows one stored picture per state. The path depends on the recipe, never on the state: the recipe with eyes part 17 and mouth part 13 (Big eyes, the default) is always live, and every other recipe uses sprites and whole frames. The bench robot shows Big eyes, so every face on it is the live path, the sleepy face and the dance faces too. The idle drift is one shared core (`maipai_drift_core.h`, patches SF258 and SF261): a spring and a soft second stage move the eyes, brows, mouth, cheeks, hair and, on a live face, the glasses, nose and facial hair (one front sprite) together, each by its own share.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Path choice, once per tick | `anim.kit_face` | `fw:main/hal/maipai_kitface.cc:755` (tick), `:815` (live), `:869` (sprites), `:914` (whole frame) | shipped | `self.character.status`: `mode` kit, `state` ready |
| Sprite face (variant 2 round eyes, 3 Eyes only): pre-rendered Board masks placed, blinked and swapped, no shape drawn (SF255a, SF255b, docs/design/faces/glass-fidelity-plan.md) | `anim.kit_face` | `fw:main/hal/maipai_facesprite_core.h`, `fw:main/hal/maipai_facesprite_data.h`, `fw:main/hal/maipai_kitface.cc` (sprite_step), `scripts/export-face-sprites.py`, `scripts/glass-diff.py` | built, not yet flashed | `self.character.status`: `sprite_active` true, `sprite_style` round_eyes; a devcapture per state passes `scripts/glass-diff.py` |
| Live path: the Big eyes (pupil, glints, ring, lids, brows, mouth, dots, snore) and the tall eyes (clean, no pupil), drawn as shapes | `anim.bigeye` | `fw:main/hal/maipai_kitface.cc:553`, `fw:main/hal/maipai_bigeye_core.h`, `fw:main/hal/maipai_bigeye_draw.cc`, `fw:main/hal/maipai_kitface_core.h:173` | shipped | `self.character.status`: `layers_live` true and `layers_bytes` 0. Read on 12524: true and 0 |
| Sprite path: six part pictures moved by springs | `anim.kit_sprites` | `fw:main/hal/maipai_kitface.cc:1114` (build), `:344` (move), `fw:main/hal/maipai_kitmotion_core.h`, `fw:main/hal/maipai_kitlayer_core.h` | partial (in the image, not shown by the default face) | `self.character.status`: `layers_live` false, `layers_on` true, `layers_bytes` above 0 |
| Whole-frame path: 39 stored pictures | `anim.kit_frames` | `fw:main/hal/maipai_kitface.cc:914`, `fw:main/hal/maipai_emotions_table.h:23` | shipped | `self.character.status`: `frames_ready` 39 of `frames_total` 39. Read on 12524: 39 of 39 |
| Stock avatar shell: state only, plus the speech bubble | `anim.avatar_shell` | `fw:main/stackchan/avatar/skins/default/default.cpp:39`, `firmware/patches/SF239-remove-procedural-face.patch` | shipped | none read-only: the proof is the code. No tool reports the shell |
| State inputs: emotion, speaking, listening, held word | `anim.kit_face` | `fw:main/hal/board/stackchan_display.cc:1913`, `:2488`, `:1671`, `fw:main/hal/maipai_capture.cc:427` | shipped | `self.character.status`: `emotion`, `pose`, `want` |
| Named faces: reaction and dance words | `anim.named_faces` | `fw:main/hal/maipai_bigeye_core.h:785` (live rows), `fw:main/hal/maipai_emotions_table.h:23` (frames), `fw:main/hal/maipai_dance_session.cc:68` | shipped (a code table, not pack data) | none read-only: a dance or `self.character.pose` changes the face |
| Pack and recipes | `looks.kit_faces` | `host/maipai_body/face_kit.mpk2`, `host/maipai_body/face_kit_recipes.json`, `scripts/face-kit-pack.py:105`, `host/maipai_body/kit_faces.py` | shipped | `self.character.status`: `kit_bytes` 51736, `kit_version` 12, `recipe`, `ids`. Read on 12524: bigeyes, `17,0,13,...` |
| Speaking mouth | `anim.mouth` | `fw:main/hal/maipai_capture.cc:427`, `fw:main/hal/maipai_kitface.cc:576` | shipped | none read-only: `self.face.mouth_test` moves the mouth |
| On-screen gaze | `anim.gaze` | `fw:main/hal/maipai_kit.cc:486`, `fw:main/stackchan/modifiers/beat_dance.h:149` | partial (live path only; other faces answer `applied` false) | none read-only: `self.face.gaze` moves the eyes |
| Overlays and effects | `looks.overlay` | `fw:main/hal/maipai_fx.cc:713` | shipped | `self.overlay.status` (not on the lab host's tool list) |

## Clean eyes belong to the tall eyes; the Big eyes are as they were

Owner rule, 2026-11-25, for the tall eyes only (selectable, not the default: `fw:main/hal/maipai_twineyes_core.h`): an eye is a plain solid shape, with no pupil, no iris and no glint in any state; only an effect (heart, spiral, star, X) draws inside it. `host/tests/firmware/twineyes_core_test.c` fails when an ordinary state draws a round shape inside an eye. The old Big eyes variant (`maipai_kitface_set_variant(1)`, `self.face.set` variant 1) keeps its pupil, glints, ring, mouth, brows, tints and motion exactly as before commit 228135b0, which had taken them out of the shared shape code beyond what the owner asked (2026-11-26: did you change the Big eyes). Patch SF253 restores them; `host/tests/test_bigeyes_classic.py` renders the Big eyes across 21 states and compares them with the goldens in `host/tests/golden/bigeyes-classic`, made from the commit before 228135b0, so they cannot drift again.

## Which state is drawn by what

This is the default Big eyes face, the one on the bench robot. Every row is the live path (`live_step`). The second column is the code that makes that state look the way it does.

| State | What makes the look | Where |
|---|---|---|
| Idle | drift, blink, breathing; neutral pose | `fw:main/hal/maipai_kitface.cc:597` (`L.idle`) |
| Sleepy (emotion 5) | the lid mode `MKM_LID_SLEEPY`: a nod-off loop on the lids. Only the tired state yawns (line 213), so the sleepy mouth stays still | `fw:main/hal/maipai_kitface_core.h:210`, `fw:main/hal/maipai_kitmotion_core.h:374` |
| Tired (7) | low lids and a yawn | `fw:main/hal/maipai_kitface_core.h:213` |
| Closing (8), sleeping (9) | lids shut; sleeping adds the snore puff and the drool drop | `fw:main/hal/maipai_kitface_core.h:211`, `:214` |
| Other emotions | a pose per emotion that the parts ease toward; angry and sad add a tint; love adds a heart beat | `fw:main/hal/maipai_bigeye_core.h:132` |
| Thinking | the doubt pose and three waving dots | `fw:main/hal/maipai_kitface_core.h:197` |
| Speaking | keeps the emotion; the mouth opens with the voice level | `fw:main/hal/maipai_kitface.cc:576` |
| Listening | keeps the emotion; nothing else changes | `fw:main/hal/maipai_kitface_core.h:193` |
| Muted, camera off, quiet | sealed mouth; lowered lids; sleeping face with two pause bars | `fw:main/hal/maipai_kitface_core.h:206` |
| Dance faces and reactions (happy, serene, laughing, love, surprised, wink, silly, excited) | a word held on the face: a row of flags (grin, wink, tongue, both eyes shut) | `fw:main/hal/maipai_dance_ladder_core.h:405`, `fw:main/hal/board/stackchan_display.cc:1671`, `fw:main/hal/maipai_bigeye_core.h:785` |
| Dance eyes | a gaze handed to the live face on each beat | `fw:main/stackchan/modifiers/beat_dance.h:149` |
| Timer ringing or clock showing | the kit face hides; the clock or timer screen draws | `fw:main/hal/maipai_kitface.cc:798` |

For any other recipe the same states come from the sprite path when every part picture for that state is ready, and from the whole-frame picture otherwise (`fw:main/hal/maipai_kitface.cc:869`, `:914`). A wink or a silly face on those recipes is a frame of the emotion table (`fw:main/hal/maipai_emotions_table.h:23`): sprites when the sprite set passed that frame at build, the whole-frame picture otherwise (`fw:main/hal/maipai_kitface.cc:697`).

## Measured on the bench robot

Read with `self.character.status` through `scripts/fw_link.py` on 2026-11-25, build 12524 (`self.version.get`: `fw_build` 12524, `image_kind` nofont).

- First read: `emotion` 5 (sleepy), `pose` listening, `recipe` bigeyes, `layers_live` true, `layers_bytes` 0, `motion_on` true. So the face state was sleepy and the live path was the one drawing. No picture was taken: this image cannot capture the screen.
- Second read, a few minutes later: `emotion` 0, `layers_live` true, `motion_ticks` up from 164709 to 166724.
- Third read, through `stackchan map` after another session loaded build 12527: `emotion` 5 (sleepy) again, `recipe` bigeyes, `layers_live` true, `layers_bytes` 0. The sleepy face is the live path on this build too.
- `pose` said listening while the emotion was sleepy. That is by design: `pose` is the whole-frame choice, and the live path keeps the emotion while listening.

## Known gaps

- The animated eyes are code, not a part. The live path reads only the background and two colors from the pack (`fw:main/hal/maipai_kitface.cc:1068`). A second face cannot reuse them by naming a part.
- The live path is tied to one recipe by two numbers (`fw:main/hal/maipai_kitface_core.h:171`). A recipe with eyes 17 and another mouth falls to the sprite path.
- Pack parts hold still poses only, no frame sequences and no motion rules (`scripts/face-kit-pack.py:105`). Sprite motion is one set of springs for every recipe (`fw:main/hal/maipai_kitmotion_core.h`).
- Dance and reaction faces are rows of a code table, not recipes or pack data (`fw:main/hal/maipai_bigeye_core.h:785`).
- No tool or page lets a person build a face from parts. `host/maipai_body/kit_faces.py` only lists the 56 recipes of the snapshot.

## Unproven

- UNPROVEN: the sprite path moves well on the real robot. Deciding check: pick another face on the Face page, then read `self.character.status` (`layers_live` false, `layers_on` true, `motion_ticks` rising). This changes the face, so it needs the owner's word.
- UNPROVEN: the dance faces show on the glass of build 12524. The code path is read (SF248 is in `firmware/patches/ORDER` since 2026-11-22). Deciding check: start a dance and record the screen. Both change state, and the nofont image has no screen capture (`self.screen.record_status` answered "Unknown tool").
- UNPROVEN: a picture of the sleepy face from the robot. Deciding check: load the devcapture image, then `stackchan look` (`host/maipai_body/cli.py:119`). The lab host does not pass `self.screen.capture_begin`.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.character.status`: `state`, `mode`, `recipe`, `ids`, `source`, `emotion`, `pose`, `layers_live`, `layers_on`, `layers_bytes`, `frames_ready`, `frames_total`, `kit_version`, `motion_level`, `motion_ticks`, `error`
- The field `layers_live` of `self.character.status` exists only when patch SF246 is in the image.
- The field `motion_ticks` of `self.character.status` exists only when patch SF229 is in the image.

## From the code

Everything below is read from the code on each run.

Unit tools (16): `self.character.clear`, `self.character.pose`, `self.character.set`, `self.character.status`, `self.face.bench_emotion`, `self.face.mouth_cues`, `self.face.mouth_test`, `self.face.set`, `self.face.thinking`, `self.overlay.clear`, `self.overlay.set`, `self.overlay.status`, `self.screen.record_begin`, `self.screen.record_end`, `self.screen.record_piece`, `self.screen.record_status`.

Build switches its patches add (5): `CONFIG_MAIPAI_FACE_CAPTIONS`, `CONFIG_MAIPAI_FACE_CONFIG`, `CONFIG_MAIPAI_FACE_FLUID`, `CONFIG_MAIPAI_FACE_THINKING`, `CONFIG_MAIPAI_FACE_TOD`.

Settings keys (4): `robot.face.variant`, `robot.face.mouth`, `robot.face.brows`, `robot.face.night`.

Face recipes (56 in `host/maipai_body/face_kit_recipes.json`: 7 calm, 7 character, 28 ladder, 8 object, 6 sample). Default: `bigeyes`.

Eye parts in use: 14. Recipes that share their eye part with another recipe: 49. Eye part ids and how many recipes use each: 1 (11), 2 (7), 3 (8), 6 (7), 7 (5), 8 (6), 10 (1), 11 (1), 12 (1), 13 (1), 14 (1), 15 (1), 17 (1), 18 (5).

Live path: eyes part 17 with mouth part 13 (read from the patches). Recipes drawn live: `bigeyes`. Recipes with only one of the two live parts (they fall to sprites): none.

Firmware files its patches touch (109; the number is how many patches): `firmware/main/hal/maipai_kitface.cc` (33), `firmware/main/hal/maipai_kit.cc` (27), `firmware/main/hal/maipai_face.cc` (23), `firmware/main/hal/board/stackchan_display.cc` (22), `firmware/main/stackchan/avatar/skins/default/default.h` (19), `firmware/main/stackchan/avatar/skins/default/default.cpp` (18), `firmware/main/hal/maipai_kitface.h` (17), `firmware/main/stackchan/avatar/skins/default/eyes.cpp` (14), `firmware/main/stackchan/avatar/skins/default/mouth.cpp` (14), `firmware/main/Kconfig.projbuild` (12), `firmware/main/hal/maipai_assets.cc` (12), `firmware/main/hal/maipai_kitface_core.h` (12), `firmware/main/hal/maipai_kit_core.h` (11), `firmware/main/hal/maipai_look_core.h` (11), `firmware/main/hal/maipai_kitmotion_core.h` (10), `firmware/main/hal/maipai_fx.cc` (9), `firmware/main/hal/maipai_parts_core.h` (9), `firmware/main/hal/maipai_basekit_data.h` (8), `firmware/main/hal/maipai_face.h` (8), `firmware/main/hal/hal_mcp.cpp` (7) and 89 more.

## Patches

121 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `C05` | C05-sleeping-face | stackchan_display.cc |
| patch `125` | 125-keyframe-size-zero | animation.h |
| patch `F01` | F01-face-config | Kconfig.projbuild, stackchan_display.cc, hal_mcp.cpp, maipai_face.cc and 7 more |
| patch `F02` | F02-face-captions | Kconfig.projbuild, stackchan_display.cc, maipai_face.cc, maipai_face.h |
| patch `F03` | F03-face-time-of-day | Kconfig.projbuild, maipai_face.cc, maipai_face_tod_core.h, default.cpp and 2 more |
| patch `F05` | F05-face-thinking-cue | Kconfig.projbuild, stackchan_display.cc, maipai_face.cc, maipai_face.h and 3 more |
| patch `U01` | U01-face-decorators | Kconfig.projbuild, hal_mcp.cpp, maipai_decor.cc, maipai_decor.h and 2 more |
| patch `U06` | U06-face-style-packs-and-languages | Kconfig.projbuild, maipai_face.cc, maipai_face_clock_core.h, maipai_face_core.h and 6 more |
| patch `H02` | H02-face-fluid-motion | Kconfig.projbuild, stackchan_display.cc, hal.cpp, maipai_facefx.cc and 7 more |
| patch `H03` | H03-picture-face-core | maipai_picface_core.h |
| patch `H04` | H04-picture-face-unit | Kconfig.projbuild, hal_mcp.cpp, maipai_face.cc, maipai_face.h and 4 more |
| patch `X01` | X01-look-core-and-skin | maipai_look_core.h, emotion.h, feature.h, default.cpp and 4 more |
| patch `X02` | X02-face-styles-colours-and-battery | stackchan_display.cc, maipai_daily.cc, maipai_decor.cc, maipai_decor_core.h and 5 more |
| patch `TA02` | TA02-screen-effects-and-governor | Kconfig.projbuild, stackchan_display.cc, maipai_face.cc, maipai_fx.cc and 2 more |
| patch `TA03` | TA03-overlay-engine | stackchan_display.cc, maipai_fx.cc, maipai_overlay_core.h |
| patch `TA04` | TA04-speech-bubble | maipai_face.cc, maipai_fx.cc, default.h, speech_bubble.cpp |
| patch `V10` | V10-face-design-shapes | maipai_look_core.h, default.cpp, default.h, eyes.cpp and 1 more |
| patch `V12` | V12-chunky-mouth-on-anime-eyes | maipai_look_core.h, mouth.cpp |
| patch `V21` | V21-dirty-rectangles-and-color-steps | maipai_dirty_core.h, default.cpp, eyes.cpp, mouth.cpp |
| patch `V22` | V22-fast-gaze-and-pose-springs | maipai_facefx_core.h, maipai_look_core.h, default.h, eyes.cpp and 1 more |
| patch `N04` | N04-face-zone | maipai_look_core.h, default.cpp, default.h, eyes.cpp and 1 more |
| patch `V23` | V23-face-pictures-for-eyes-and-mouth | maipai_sprite_core.h, default.h, eyes.cpp, mouth.cpp |
| patch `V25` | V25-face-loop-holds-the-screen-lock-less | hal.cpp, stackchan.h |
| patch `V26` | V26-two-half-buffers-overlap-draw-and-flush | stackchan_display.cc |
| patch `O01` | O01-overlay-engine-bigger-shapes-and-combinations | maipai_overlay_core.h |
| patch `FI05` | FI05-captions-default-off | maipai_prefs_core.h |
| patch `O03` | O03-governor-hysteresis-grace-floor-staged-unhide | maipai_fx.cc, maipai_fx_core.h, maipai_overlay_core.h |
| patch `FI07` | FI07-picface-uses-psram-inflate | maipai_inflate.h, maipai_picface.cc |
| patch `UI06` | UI06-sleepy-nods-off-sleeping-snores | stackchan_display.cc, maipai_fx.cc, maipai_look_core.h |
| patch `NX07` | NX07-no-z-letters-over-the-keypad | maipai_fx.cc, maipai_lock.cc, maipai_lock.h |
| patch `MD02` | MD02-dance-faces-wink-silly-grin-serene-excited | stackchan_display.cc, default.h, eyes.cpp, mouth.cpp |
| patch `UX01` | UX01-style-mouth-widths | maipai_look_core.h |
| patch `UX03a` | UX03a-eyes-only-mute-mark | maipai_look_core.h, mouth.cpp |
| patch `UX03b` | UX03b-effects-on-the-face-only | maipai_fx.cc |
| patch `UX06` | UX06-face-rests-under-covers | maipai_screens.h, default.cpp, stackchan.h |
| patch `SF10` | SF10-mouth-cues-tool | maipai_face.cc, maipai_facefx.cc, maipai_facefx.h, maipai_mouthcue_core.h |
| patch `SF24` | SF24-mouth-cues-in-psram | maipai_face.cc, maipai_facefx.cc |
| patch `SF30` | SF30-mouth-cues-append | maipai_face.cc, maipai_facefx.cc, maipai_facefx.h, maipai_mouthcue_core.h |
| patch `SF32` | SF32-hello-mouth-cues-append | websocket_protocol.cc |
| patch `SF58` | SF58-three-face-styles | maipai_face.cc, maipai_face_core.h, maipai_pages_core.h |
| patch `UXF01` | UXF01-face-style-recipes | maipai_look_core.h, default.cpp, default.h |
| patch `SF117` | SF117-installed-face-styles-drive-the-face | maipai_assets.cc, maipai_face.cc, maipai_face.h, maipai_style_assets.cc and 1 more |
| patch `UXF02` | UXF02-extended-moods | maipai_look_core.h, emotion.h |
| patch `UXF03` | UXF03-cartoon-eyes | maipai_look_core.h, default.cpp, default.h, eyes.cpp and 1 more |
| patch `SF118` | SF118-bench-unsigned-face-styles | Kconfig.projbuild, maipai_assets.cc |
| patch `SF119` | SF119-face-config-chooses-installed-recipes | maipai_face.cc, maipai_style_assets.cc, maipai_style_assets.h |
| patch `SF123` | SF123-face-config-names-the-recipe-in-use | maipai_assets.cc, maipai_face.cc, maipai_style_assets.cc, maipai_style_assets.h |
| patch `SF168` | SF168-face-parts-pack-core | maipai_parts_core.h |
| patch `SF171` | SF171-face-kit-character-tools | hal_mcp.cpp, maipai_kit.cc, maipai_kit.h, maipai_kit_core.h and 2 more |
| patch `SF172` | SF172-kit-flash-on-main-task-boot-loop-safety | maipai_kit.cc, maipai_kit_core.h |
| patch `SF174` | SF174-hide-style-extras-under-picture-faces | maipai_picface.cc, default.cpp, default.h |
| patch `SF175` | SF175-one-active-look | maipai_face.cc, maipai_kit.cc, maipai_kit.h, maipai_picface.cc and 4 more |
| patch `SF176` | SF176-sync-style-push-keeps-kit | maipai_face.cc, maipai_kit.cc |
| patch `SF178` | SF178-no-reaction-marks-over-picture-faces | maipai_decor.cc, avatar.h, default.cpp, head_pet.h and 1 more |
| patch `SF181a` | SF181a-kit-poses-16-and-frame-table | maipai_kit_core.h, maipai_parts_core.h |
| patch `SF181b` | SF181b-kit-face-owner | stackchan_display.cc, maipai_face.cc, maipai_kit.cc, maipai_kit_core.h and 3 more |
| patch `SF181c` | SF181c-kit-frames-rle | maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h, maipai_rle16_core.h |
| patch `SF183` | SF183-kit-pose-status-and-pose-tool | maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h, maipai_kitface_core.h |
| patch `SF190` | SF190-kit-emotion-frames | stackchan_display.cc, maipai_emotions_table.h, maipai_kit.cc, maipai_kit_core.h and 3 more |
| patch `SF191` | SF191-kit-emotion-motion | maipai_kitface.cc, maipai_kitface_core.h |
| patch `SF192` | SF192-kit-wink-brow-tint | maipai_emotions_table.h, maipai_kit.cc, maipai_kit_core.h, maipai_parts_core.h |
| patch `SF195` | SF195-headless-avatar | maipai_faceprov_core.h, maipai_kitface.cc, default.cpp, default.h and 2 more |
| patch `SF197` | SF197-emotion-table-v2 | maipai_emotions_table.h, maipai_kitface.cc, maipai_kitface_core.h |
| patch `SF198` | SF198-base-kit-in-image | maipai_assets.cc, maipai_assets.h, maipai_assets_core.h, maipai_basekit.cc and 5 more |
| patch `SF199` | SF199-kit-version-gate | maipai_kit.cc, maipai_parts_core.h |
| patch `SF201` | SF201-base-kit-stock-and-guard | maipai_assets.cc, maipai_basekit_core.h, maipai_basekit_data.h |
| patch `SF202` | SF202-kit-privacy-frames | stackchan_display.cc, maipai_faceprov_core.h, maipai_kitface.cc, maipai_kitface.h and 1 more |
| patch `SF203` | SF203-kit-error-source | stackchan_display.cc, maipai_kitface_core.h |
| patch `SF204` | SF204-record-kit-face | maipai_prov_core.h, maipai_prov_kit_core.h, maipai_provision.cc |
| patch `SF208` | SF208-kit-first-frame | stackchan_display.cc, maipai_basekit_core.h, maipai_basekit_data.h, maipai_kit.cc and 4 more |
| patch `SF209` | SF209-remove-picface-decor-style-assets | Kconfig.projbuild, stackchan_display.cc, hal_mcp.cpp, maipai_assets.cc and 12 more |
| patch `SF220` | SF220-headless-avatar-keeps-objects | default.cpp |
| patch `SF212` | SF212-kit-status-look | maipai_basekit.cc, maipai_kit.cc, maipai_kit.h, maipai_kit_core.h and 1 more |
| patch `SF214` | SF214-kit-listening-muted-rows-v11 | maipai_basekit_data.h, maipai_kit_core.h, maipai_parts_core.h, maipai_prov_kit_core.h |
| patch `SF213` | SF213-kit-first-persistent | maipai_assets.cc, maipai_assets.h, maipai_assets_core.h, maipai_basekit_data.h and 5 more |
| patch `SF215` | SF215-remove-face-style-system | hal_mcp.cpp, maipai_apps.cc, maipai_apps_core.h, maipai_face.cc and 10 more |
| patch `SF225` | SF225-kit-boot-parse-null-why | maipai_kit.cc |
| patch `SF228a` | SF228a-kit-part-sprite-composer | maipai_parts_core.h |
| patch `SF228b` | SF228b-kit-face-layer-view | maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h, maipai_kitlayer_core.h |
| patch `SF228c` | SF228c-layer-status-front | maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h, maipai_kitlayer_core.h |
| patch `SF228d` | SF228d-layer-check-buffer | maipai_kitface.cc, maipai_kitlayer_core.h |
| patch `SF229` | SF229-kit-motion | maipai_kit_anim_const.h, maipai_kitface.cc, maipai_kitface.h, maipai_kitmotion_core.h |
| patch `SF238` | SF238-bigeyes-motion | maipai_kit_anim_const.h, maipai_kitface.cc, maipai_kitface.h, maipai_kitface_core.h and 2 more |
| patch `SF239` | SF239-remove-procedural-face | stackchan_display.cc, maipai_assets.cc, maipai_face.cc, maipai_face_core.h and 13 more |
| patch `SF240` | SF240-kit-boot-fallback | maipai_basekit.cc, maipai_basekit.h, maipai_basekit_data.h, maipai_kit.cc and 4 more |
| patch `SF241` | SF241-kit-frame-rows | maipai_basekit_data.h, maipai_kit_core.h |
| patch `SF242` | SF242-kit-purge-stale-face-data | maipai_assets.cc, maipai_assets.h, maipai_basekit.cc, maipai_facepurge_core.h and 2 more |
| patch `SF243` | SF243-remove-old-face-leftovers | Kconfig.projbuild, stackchan_display.cc, maipai_assets.cc, maipai_basekit_core.h and 13 more |
| patch `SF244` | SF244-bigeye-live-core | maipai_bigeye_core.h, maipai_bigeye_draw.cc, maipai_bigeye_draw.h |
| patch `SF245` | SF245-bigeye-motion-numbers | maipai_kit_anim_const.h, maipai_kitmotion_core.h |
| patch `SF246` | SF246-bigeye-kitface-wiring | maipai_kitface.cc, maipai_kitface_core.h |
| patch `SF247` | SF247-bigeye-gaze-and-frame-recorder | maipai_capture.cc, maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h |
| patch `SF248` | SF248-bigeye-dance-eyes-and-reaction-faces | stackchan_display.cc, hal_mcp.cpp, maipai_dance_ladder_core.h, beat_dance.h |
| patch `FP02` | FP02-live-parts-asked-per-shelf | maipai_kitface_core.h |
| patch `SF249` | SF249-tall-eyes | maipai_kitface.cc, maipai_kitface.h, maipai_twineyes_core.h |
| patch `SF250` | SF250-tall-eyes-every-state | maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h, maipai_twineyes_core.h |
| patch `SF251` | SF251-tall-eyes-dance-gaze | maipai_kitface.cc, maipai_twineyes_core.h |
| patch `SF252` | SF252-tall-eyes-happy-arch | maipai_kitface.cc, maipai_twineyes_core.h |
| patch `SF253` | SF253-bigeyes-classic-restored | maipai_kitface.cc |
| patch `SF254` | SF254-bigeyes-default | maipai_kitface.cc |
| patch `SF255a` | SF255a-board-face-sprite-data | maipai_facesprite_data.h |
| patch `SF255b` | SF255b-board-face-sprite-player | maipai_facesprite_core.h, maipai_kit.cc, maipai_kitface.cc, maipai_kitface.h and 1 more |
| patch `SF256` | SF256-fixed-blink-interval | maipai_bigeye_core.h, maipai_facesprite_core.h, maipai_kitface_core.h, maipai_kitmotion_core.h and 1 more |
| patch `SF257` | SF257-kit-reader-accepts-version-13 | maipai_parts_core.h, maipai_prov_kit_core.h |
| patch `SF260` | SF260-kit-face-change-fast-and-never-refused | maipai_kit.cc, maipai_kitcompose_core.h, maipai_kitface.cc, maipai_kitface.h and 1 more |
| patch `SF258` | SF258-sprite-decor-drifts-with-the-eyes | maipai_drift_core.h, maipai_facesprite_core.h, maipai_kitface.cc, maipai_kitlayer_core.h and 2 more |
| patch `SF261` | SF261-smoother-drift-and-glasses-on-live-faces | maipai_drift_core.h, maipai_facesprite_core.h, maipai_kitface.cc, maipai_kitlayer_core.h and 1 more |
| patch `SF262` | SF262-character-mouth-opens-from-a-thin-line | maipai_kitmotion_core.h |
| patch `SF263` | SF263-kit-reader-accepts-version-14 | maipai_parts_core.h, maipai_prov_kit_core.h |
| patch `SF264` | SF264-kit-reader-accepts-version-15 |  |
| patch `SF266` | SF266-character-mouth-changes-shape-per-syllable | maipai_kitface.cc, maipai_kitmotion_core.h |
| patch `SF267` | SF267-refresh-profile-in-the-recorder | maipai_capture.cc |
| patch `SF268` | SF268-face-drawing-task-above-audio | stackchan_display.cc |
| patch `SF269` | SF269-longer-blink-and-gaze-ease | maipai_kit_anim_const.h |
| patch `SF271` | SF271-slower-pose-and-brow-spring | maipai_kit_anim_const.h |
| patch `SF272` | SF272-purge-keeps-the-installed-face-pack | maipai_assets.cc, maipai_facepurge_core.h |
| patch `SF273` | SF273-no-built-in-face-pack | maipai_assets.cc, maipai_assets.h, maipai_basekit.cc, maipai_basekit.h and 3 more |
| patch `SF274` | SF274-face-change-fades-out-and-in | maipai_kitface.cc, maipai_kitmotion_core.h |
| patch `SF275` | SF275-state-change-lid-eases | maipai_kit_anim_const.h, maipai_kitmotion_core.h |
| patch `SF292` | SF292-screen-library-heap-in-psram | maipai_lv_mem.c, sdkconfig.defaults |
| patch `SF295` | SF295-screen-task-sleeps-during-a-frame-transfer | stackchan_display.cc, maipai_flushwait.cc, maipai_flushwait.h |

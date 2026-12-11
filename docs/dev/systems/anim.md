# Animation

System `anim`, layer 4 (Face and character). Owner: firmware track. State on StackChan: designed.

Draws the face and the screen around it. One owner (the kit face) picks one of three draw paths each tick: live shapes, part sprites or a whole-frame picture. The stock drawn face is deleted.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L4_FACE` |
| Loads | always |
| Memory and CPU budget | internal 2 KB, dma 0 KB, psram 400 KB, flash 250 KB, cpu 15% (cap) |
| Capabilities | face, display_layers |

Never:

- touch the screen bus, a servo or a pixel directly
- make or delete an object while it ticks
- tick while the screen is still

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Engine: clock, tracks, timelines, channels (`anim.engine`) | service | designed | none | none | `host/tests/test_kit_animation_spec.py`, `host/tests/test_kit_anim_const.py` |
| Kit face owner: reads the state, picks the draw path (`anim.kit_face`) | service | built | none | none | `host/tests/firmware/kitface_core_test.c`, `host/tests/test_kit_face_preview.py`, `host/tests/test_kit_first_frame.py`, `host/tests/test_kit_frame_rows.py`, `host/tests/test_kit_pose_tool.py`, `host/tests/test_vu_kit_animation.py` |
| Live Big eyes face: shapes drawn on each refresh (`anim.bigeye`) | service | built | `self.face.set` | none | `host/tests/firmware/twineyes_core_test.c`, `host/tests/test_twineyes_core.py`, `host/tests/test_sf249_internal_ram.py`, `host/tests/test_face_options.py`, `host/tests/test_bigeyes_classic.py`, `host/tests/firmware/bigeye_core_test.c`, `host/tests/test_bigeye_core.py`, `host/tests/test_face_live_part_ids.py`, `host/tests/firmware/kitface_core_test.c`, `host/tests/test_firmware_sf248_patch.py` |
| Sprite layers moved by springs (every other recipe) (`anim.kit_sprites`) | service | built | none | none | `host/tests/firmware/kitmotion_core_test.c`, `host/tests/firmware/kitlayer_core_test.c`, `host/tests/test_vu_kit_animation.py` |
| Whole-frame pictures, one per state (`anim.kit_frames`) | service | built | none | none | `host/tests/test_kit_frame_rows.py`, `host/tests/test_kit_first_frame.py`, `host/tests/test_emotions_table.py` |
| Reaction and dance face words (a code table) (`anim.named_faces`) | behavior | built | none | none | `host/tests/test_firmware_sf248_patch.py`, `host/tests/test_emotions_table.py` |
| Stock avatar shell: state only, speech bubble (`anim.avatar_shell`) | service | built | none | none | `host/tests/test_headless_avatar_objects.py` |
| Privacy and error frames (`anim.privacy_frames`) | behavior | built | none | none | `host/tests/test_kit_privacy_frames.py`, `host/tests/test_kit_error_source.py` |
| Face settings and time of day (`anim.config`) | service | built | none | none | `host/tests/test_faces.py`, `host/tests/test_stackchan_face_set.py` |
| Mouth cues (`anim.mouth`) | service | built | `self.face.mouth_cues`, `self.face.mouth_test` | none | `host/tests/test_mouth_cues.py`, `host/tests/test_mouth_cues_wiring.py`, `host/tests/test_vu_tools_mouth_cues.py` |
| Gaze (`anim.gaze`) | service | built | `self.face.gaze` | none | `host/tests/test_stackchan_gaze.py`, `host/tests/test_speaker_gaze.py` |
| Thinking and listening faces (`anim.thinking`) | behavior | built | `self.face.thinking` | none | `host/tests/test_stackchan_listening_thinking_faces.py` |
| Idle life: blink, drift, breathing (`anim.idle`) | behavior | built | none | none | `host/tests/test_stackchan_idle_faces.py`, `host/tests/test_stackchan_idle_sleep.py` |
| Clock face and timer countdown (`anim.clock_face`) | behavior | built | `self.face.show_clock` | none | `host/tests/test_clock_styles.py` |
| Captions and text zone (`anim.text_zone`) | service | built | none | none | `host/tests/test_stackchan_captions.py`, `host/tests/test_turn_caption_only.py` |
| Banner strip and glyphs (`anim.banner`) | service | built | `self.banner.set`, `self.banner.face_seen`, `self.bench.show_away_notice`, `self.speech.health`, `self.brain.state` | none | `host/tests/test_banner_preview_parity.py`, `host/tests/test_degraded_banner.py`, `host/tests/test_away_page.py`, `host/tests/test_firmware_hearspeak.py`, `host/tests/test_firmware_hs02.py`, `host/tests/test_firmware_hs03.py`, `host/tests/test_palette_match.py`, `host/tests/test_firmware_hs05.py`, `host/tests/test_firmware_hs06.py`, `host/tests/test_firmware_hs07.py`, `host/tests/test_brain_state_push.py`, `host/tests/test_speech_health_push.py` |
| Swipe pages and control sheet (`anim.pages`) | service | built | `self.page.clock_style`, `self.page.show`, `self.page.tiles`, `self.shortcuts.set`, `self.page.bench_swipe`, `self.page.bench_tap`, `self.pages.get`, `self.pages.set`, `self.pages.status` | none | `host/tests/test_swipe_pages.py`, `host/tests/test_firmware_pages_patches.py`, `host/tests/test_unknown_page.py` |
| Face bench and snapshot tools (`anim.bench`) | service | built | `self.face.bench_caption`, `self.face.bench_emotion`, `self.face.bench_fps`, `self.face.bench_mode`, `self.face.bench_run`, `self.face.bench_speak`, `self.face.snapshot` | none | `host/tests/test_vu_tools_face.py`, `host/tests/test_vu_tools_face2.py` |
| Expression cue engine for any body (`anim.expression`) | adapter | built | none | none | `host/tests/test_expression_engine.py`, `host/tests/test_expression_cue_mapping.py`, `host/tests/test_expression_renderer.py`, `host/tests/test_stackchan_expression.py` |
| Twin Eyes face: generic parts and motion presets (design, 42 animation cards) (`anim.twin_eyes`) | asset | designed | none | none | none yet |
| Rubber hose face: yellow field, shiny eyes, freckles, 22 animation cards (design) (`anim.rubber_hose`) | asset | designed | none | none | none yet |

## What draws what

| Component | Draws |
|---|---|
| `anim.kit_face` | nothing itself: it picks anim.bigeye, anim.kit_sprites or anim.kit_frames each tick; hides the face under the clock and a ringing timer |
| `anim.bigeye` | every state of the Big eyes recipe (eyes part 17 with mouth part 13, the default): idle, sleepy, tired, sleeping, each emotion, thinking, speaking, listening, muted, camera off, quiet, dance and reaction faces, dance eyes |
| `anim.kit_sprites` | every state of a recipe that is not Big eyes, when all part pictures for that state are ready: six part pictures from the pack, moved by one shared set of springs |
| `anim.kit_frames` | a state of a recipe that is not Big eyes when the sprite set cannot show that frame: the frame did not pass the build check, a sprite is missing, or it is a moving frame |
| `anim.named_faces` | nothing itself: it turns a word (wink, silly, serene, excited, laughing) into flags for anim.bigeye or a frame number for anim.kit_frames |
| `anim.avatar_shell` | no eyes and no mouth (the stock drawn face was deleted by patch SF239); only the speech bubble |

Design notes: `docs/design/foundation/how-it-works/face-and-animation.md`, `docs/design/foundation/20-animation-system.md`, `docs/design/kit-animation-spec.md`, `docs/design/foundation/ARCHITECTURE.md`, `docs/design/faces/README.md`.


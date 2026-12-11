# Vision

System `vision`, layer 5 (Extras). Owner: firmware track. State on StackChan: built.

The camera, the shared frame, face detect and face seek. Nothing is captured with the privacy switch on or the cue off, and no frame leaves except to the paired host.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_SYS_VISION` |
| Loads | on_demand |
| Memory and CPU budget | internal 8 KB, dma 0 KB, psram 384 KB, flash 110 KB, cpu 20% (cap) |
| Capabilities | camera, face_seek |

Never:

- capture with the privacy switch on or the cue off
- send a frame anywhere but the paired host
- keep the detect model loaded when idle

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Camera and frame lease (`vision.camera`) | driver | built | `self.camera.snap_begin`, `self.camera.snap_piece`, `self.camera.snap_end`, `self.system.park_camera`, `self.avatar.status` | none | `host/tests/test_camera_frame.py`, `host/tests/test_park_camera.py`, `host/tests/test_camera_sweep_table.py`, `host/tests/test_stackchan_camera_stream.py`, `host/tests/test_firmware_avatar_patch.py` |
| Camera-on cue (`vision.cue`) | service | built | `self.camera.cue_test` | `camera` | `host/tests/test_kit_privacy_frames.py` |
| Face detect model (`vision.detect`) | service | built | `self.look.detect_status`, `self.look.detect_test`, `self.look.detect_track` | `face_seen` | `host/tests/test_firmware_face_detect.py`, `host/tests/test_stackchan_face_seen.py` |
| Face seek and look owner (`vision.seek`) | behavior | built | `self.look.status`, `self.look.claim`, `self.look.release`, `self.look.calibrate`, `self.look.bench_address` | none | `host/tests/test_firmware_seek_core.py`, `host/tests/test_firmware_seek_wire.py`, `host/tests/test_look_owner.py`, `host/tests/test_stackchan_look_settings.py` |
| Consent-gated face recognition (`vision.recognize`) | adapter | built | none | none | `host/tests/test_vision_detect.py`, `host/tests/test_vision_yunet.py` |
| Find the person, then the face, then follow (`vision.track`) | behavior | built | none | none | `host/tests/test_stackchan_vision.py`, `host/tests/test_stackchan_person_then_face.py`, `host/tests/test_stackchan_wake_look.py`, `host/tests/test_stackchan_face_watch.py` |
| Scene description and ambient notes (`vision.describe`) | adapter | built | none | none | `host/tests/test_stackchan_vision_post.py`, `host/tests/test_ambient_vision.py`, `host/tests/test_vision_look_fast.py`, `host/tests/test_vision_capture.py` |

Design notes: `docs/design/face-seek-2026-11-17.md`, `docs/design/face-detect-esp-dl-2026-11-17.md`, `docs/design/foundation/ARCHITECTURE.md`.


# Extra faces and overlays

System `looks`, layer 5 (Extras). Owner: firmware track. State on StackChan: built.

Extra kit faces and screen overlays (rain, snow, confetti). One active look at a time; overlays stay out of the eyes and the text zone.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_FX` |
| Loads | on_demand |
| Memory and CPU budget | internal 2 KB, dma 0 KB, psram 256 KB, flash 60 KB, cpu 5% (cap) |
| Capabilities | overlays |

Never:

- draw over the eyes or the text zone
- run more than one look at once
- keep memory after the overlay ends

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Overlay engine (`looks.overlay`) | service | built | `self.overlay.set`, `self.overlay.clear`, `self.overlay.status` | none | `host/tests/test_firmware_fx_cores.py`, `host/tests/test_overlay_preview_parity.py`, `host/tests/test_vu_tools_page_overlay.py` |
| Overlay director and settings (`looks.overlay_host`) | adapter | built | none | none | `host/tests/test_overlay_preview_parity.py` |
| Extra kit faces (`looks.kit_faces`) | asset | built | none | none | `host/tests/test_kit_faces.py`, `host/tests/test_kit_assets.py`, `host/tests/test_face_kit_pack.py`, `host/tests/test_kit_pack_versions.py` |
| One active look (`looks.active`) | behavior | built | none | none | `host/tests/test_one_active_look.py` |

Design notes: `docs/design/overlays-2026-11-17.md`, `docs/design/face-kit-look.md`, `docs/design/foundation/ARCHITECTURE.md`.


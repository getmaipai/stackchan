# Updater

System `update`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

Takes a signed image from the paired host, writes it to the other slot, and rolls back if the new image does not prove itself. Never keeps an image that cannot reach the host.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | on_demand |
| Memory and CPU budget | internal 6 KB, dma 0 KB, psram 64 KB, flash 40 KB, cpu 30% (cap) |
| Capabilities | system |

Never:

- accept an image the paired host did not send
- keep an image after the trial loses the host
- start while a turn is open
- show or log a key

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Signed header check (`update.header`) | service | built | none | none | `host/tests/test_update_header.py`, `host/tests/test_update_header_core.py`, `host/tests/test_firmware_update_signature.py`, `host/tests/test_update_path_rejections.py` |
| Fetch and write to the other slot (`update.flash`) | service | built | `self.firmware.update` | `firmware_update_started`, `firmware_update_progress`, `firmware_update_done`, `firmware_update_failed` | `host/tests/test_stackchan_ota_unit.py`, `host/tests/test_unit_update_check.py` |
| First boot trial and rollback (`update.trial`) | behavior | built | none | `firmware_update_validated` | `host/tests/test_ota_trial_loop_alive.py` |
| Update cover on the screen (`update.cover`) | behavior | built | none | none | none yet |
| Version identity (`update.version`) | service | built | `self.version.get` | none | none yet |
| Host-side release check and sender (`update.host_sender`) | adapter | built | none | none | `host/tests/test_stackchan_updater.py`, `host/tests/test_stackchan_firmware_update.py`, `host/tests/test_release_and_update_vectors.py` |
| Lab dev over-the-air update (`update.dev_ota`) | adapter | built | none | none | `host/tests/test_dev_ota.py`, `host/tests/test_dev_ota_script.py`, `host/tests/test_dev_ota_sign.py` |
| Host program self-update with automatic go back (`update.host_self`) | service | built | none | none | `host/tests/test_host_update_channel.py` |

Design notes: `docs/design/foundation/40-updates-usb-and-ota.md`.


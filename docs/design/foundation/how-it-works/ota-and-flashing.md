# How it works: Updates and flashing rules

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `ota-and-flashing`. Systems: `update`. Status: shipped. Checked against the code of 2026-11-25.

An update is three files that the paired host serves: `app.bin`, `app.bin.hdr` (56 bytes) and `app.bin.hdr.sig` (64 bytes). The host calls `self.firmware.update`. The robot refuses an address that is not its paired host, a busy robot, a battery under 40 percent that is not charging, the same version text, and an image over 80 percent of its slot. It streams the image into the other slot and checks the signed header before it sets the boot slot. It then restarts into the new image, which is on trial. The trial keeps the image once the host link has been up for 20 s, and rolls back at 120 s otherwise. The dev path (`scripts/fw-ship-dev.sh`) uses the same tool with a dev key. USB writes are for first install and recovery only.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Signed header check: magic `MPUH1`, build above the saved floor, length, SHA-256, board id `m5cores3` | `update.header` | `fw:main/hal/maipai_updatehdr_core.h`, `fw:xiaozhi-esp32/main/ota.cc:345`, `fw:xiaozhi-esp32/main/update_verify.cc`, `host/tests/test_update_header.py` | shipped | `self.version.get` field `fw_build` (the build floor). A refused update shows as the events `firmware_update_failed` on the host. |
| Fetch and write to the other slot, update cover | `update.flash` | `fw:main/hal/maipai_update.cc:111`, `fw:main/hal/hal_mcp.cpp:755`, `host/tests/test_stackchan_ota_unit.py` | shipped | `self.version.get` field `slot` (`ota_0` or `ota_1`). `self.logs.read` line `MaipaiUpdate: update written and signature checked; restarting into the new image`. |
| First boot trial (UP01): keep after 20 s with the host up, roll back at 120 s, two crashes after the camera settles roll back | `update.trial` | `fw:main/hal/maipai_update_core.h:27`, `fw:main/hal/maipai_update.cc:273`, `host/tests/firmware/update_core_test.c`, `host/tests/test_ota_trial_loop_alive.py` | shipped | `self.logs.read` line `the new image reached the host; keeping it`, or `The new firmware did not settle within 120 seconds.`; `self.version.get` field `image` reads `installed by a signed update and confirmed`. |
| Version identity (`self.version.get`) | `update.version` | `fw:main/hal/maipai_version.cc:60`, `fw:main/hal/maipai_version_core.h:81`, `fw:main/hal/maipai_image_kind_core.h` | shipped | `self.version.get`; the fields are listed below. |
| Host release check and sender | `update.host_sender` | `host/maipai_body/bodies/stackchan/updater.py:128`, `scripts/release.sh:39`, `host/tests/test_stackchan_updater.py` | shipped | none read-only on the unit: it is host code. `scripts/release.sh` refuses a build folder with the `DEV-KEY-BUILD` marker. |
| Dev over-the-air path: sign, serve, push, wait, report | `update.dev_ota` | `scripts/fw-ship-dev.sh`, `scripts/dev-ota-sign.py`, `host/maipai_body/dev_ota.py:175`, `docs/design/dev-ota.md`, `host/tests/test_dev_ota.py` | shipped | host route `GET /api/stackchan/unit/<id>/dev/ota/status` gives the verdict. On the unit: `self.version.get` fields `fw_build`, `elf`, `built`. |
| USB flash path and the camera park | `update.flash` (host tools) | `docs/design/stuck-boot-risks.md`, `scripts/robot-power-cycle.sh`, `fw:main/hal/maipai_capture.cc:272` | partial | none read-only: `self.system.park_camera` changes state (it holds the camera in reset). It exists only in `devcapture` and `devdebug` images. |
| Image kinds and the developer key switch | `update.version` | `scripts/fw-build.sh:19`, `fw:sdkconfig.devkey.defaults`, `fw:main/Kconfig.projbuild:382` | shipped | `self.version.get` field `image_kind`; presence of `self.logs.read` shows the dev key. |

## How to read which image runs

`self.version.get` answers these fields (`fw:main/hal/maipai_version.cc:68`): `version`, `tag`, `image`, `slot`, `built`, `elf`, `internal_free`, `internal_min`, `internal_big`, `psram_free`, `psram_min`, `psram_big`, `uptime_s`, `fw_build`, `image_kind`, `features`, `self_restarts_this_hour`, `self_restart_held`, `self_restart_wait_s`, `heal_window_s_left`, `heal_boot_why`, `reset_reason`, `watchdog`.

- `fw_build` is the higher of the saved confirmed floor and the number built in. It tells two builds with the same `version` apart. The `built` date and `elf` (first nine hex characters of the ELF hash, the same word a crash report calls `sha`) do too.
- `image_kind` says only `core`, `lean` or `nofont`, from the asset store and font switches (`fw:main/hal/maipai_image_kind_core.h`). It never says `bench`, `gate` or `devcapture`.
- `image` says how it got there: `installed by a signed update and confirmed`, `...waiting to be confirmed`, or `flashed by cable; later updates must be signed`. `confirmed; no update key is built in` and `flashed by cable; wireless updates are off` mean the update key is empty.
- `tag` reads `not a release build` for a version text with `dirty` or no dot.

## Image kinds (`scripts/fw-build.sh:19`)

| Kind | Adds to the base | Notes |
|---|---|---|
| `nofont` | asset store, encrypted link support | The shipped kind. Held to a 64 KB floor under the 4,141,876 byte over-the-air limit. |
| `devcapture` | `nofont` plus `CONFIG_MAIPAI_DEV_CAPTURE`: screen capture, `self.system.park_camera`, heap marks | Dev only. The default of `fw-ship-dev.sh`. 4,082,304 bytes in the last measure in `docs/design/dev-ota.md`. |
| `devdebug` | `devcapture` plus comprehensive heap poisoning and the heap sweep | Soaks only. Never released. |
| `bench` | serial tools over the cable, face bench, games bench, memory line | Plain image (no asset store). Exempt from the size gate. |
| `gate` | the memory line only | Plain image, on-unit gate. |

A developer key (`FW_DEV_PUBKEY`, 64 hex) turns on `CONFIG_MAIPAI_DEV_TRIAL`, `CONFIG_MAIPAI_DEV_LOGS` and `CONFIG_MAIPAI_DEV_LOOK` in any kind and writes a `DEV-KEY-BUILD` marker (`scripts/fw-build.sh:58`). Without the key the update public key is empty: the image refuses every later signed update and only a USB write recovers it. Always build with `FW_DEV_PUBKEY` and `FW_BUILD` for a robot.

## The USB rules

USB resets have left the robot stuck at power on twice after USB writes (`docs/design/stuck-boot-risks.md`). The cause named there is GPIO45, the camera clock line, read high at reset; that is a hypothesis, not measured. Seven over-the-air updates restarted by software and booted every time. Rules from `docs/design/stuck-boot-risks.md`:

- Update over the air. Use esptool for recovery only.
- Before any USB write, read `otadata` first: after the first update the app may run from `ota_1`, and an app write to `0x20000` will not boot unless `otadata` points there.
- Park the camera first (`self.system.park_camera`, needs a `devcapture` image) and read `gpio45` as 0 in its answer. Nobody has yet proved this against a stuck boot (item 3 of that doc).
- If the robot does not start: unplug USB and the battery for 10 seconds, then plug in. Do not rewrite the bootloader.

## Known gaps

- `docs/design/foundation/40-updates-usb-and-ota.md` says the version answer has `board`, `kind`, `layer` and `dev_key`. The code answers none of them (`fw:main/hal/maipai_version.cc:68`). It also says the trial waits 300 s on the travel route. The code has one 120 s limit (`fw:main/hal/maipai_update_core.h:29`).
- The same doc calls UP01 a change still to build. UP01 is applied: the quiet path is unreachable (`MUC_STEP_KEEP_QUIET` is never returned by `muc_step`). A leftover log line for non-dev images still says "60 seconds without a crash" (`fw:main/hal/maipai_update.cc:285`).
- `docs/design/dev-ota.md` says the trial keeps an image after 60 s without a crash. That is the old rule. The current rule needs the host for 20 s.
- The build store is `scripts/fw-save-elf.sh`, not the `scripts/fw-build-store.py` named in doc 40. Doc 40 names a 3,900,000 byte warning line and a layer 0 refusal. `scripts/fw-build.sh` has the 64 KB floor and no layer switch.
- `self.system.park_camera` is absent from a `nofont` image, which is the shipped kind, so the camera park path is only available on dev images.

## Unproven

- UNPROVEN: the bench robot's `self.version.get` shows `image_kind` `nofont` and a `fw_build` of 12524. Deciding check: `self.version.get`, fields `image_kind` and `fw_build`.
- UNPROVEN: the camera park stops the stuck boot after a USB reset. Deciding check: `self.system.park_camera` answer with `gpio45` 0, then a reset by esptool (owner present, `docs/design/stuck-boot-risks.md` item 3).
- UNPROVEN: a rollback fires on a real broken image. Only `host/tests/firmware/update_core_test.c` and the stand-in unit test prove the rule. Deciding check: the host event `firmware_update_rolled_back` after pushing an image that cannot reach the host.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.version.get`: `image`, `slot`, `tag`

## From the code

Everything below is read from the code on each run.

Unit tools (2): `self.firmware.update`, `self.system.park_camera`.

Build switches its patches add (3): `CONFIG_MAIPAI_BOARD_ID`, `CONFIG_MAIPAI_DEV_TRIAL`, `CONFIG_MAIPAI_FW_BUILD`.

Firmware files its patches touch (24; the number is how many patches): `firmware/xiaozhi-esp32/main/ota.cc` (8), `firmware/main/hal/maipai_update.cc` (7), `firmware/main/Kconfig.projbuild` (5), `firmware/main/hal/maipai_update.h` (3), `firmware/main/hal/maipai_update_core.h` (3), `firmware/main/hal/maipai_updatehdr_core.h` (3), `firmware/xiaozhi-esp32/main/mcp_server.cc` (3), `firmware/xiaozhi-esp32/main/update_verify.cc` (3), `firmware/CMakeLists.txt` (2), `firmware/main/hal/board/hal_bridge.h` (2), `firmware/main/hal/board/stackchan.cc` (2), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/main/hal/hal.cpp` (2), `firmware/main/hal/maipai_version.cc` (2), `firmware/xiaozhi-esp32/main/update_verify.h` (2), `firmware/ca/no-public-roots.pem` (1), `firmware/main/CMakeLists.txt` (1), `firmware/main/hal/board/stackchan_display.h` (1), `firmware/main/hal/hal_mcp.cpp` (1), `firmware/main/hal/maipai_capture.cc` (1) and 4 more.

## Patches

22 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `007` | 007-unique-firmware-identity | CMakeLists.txt |
| patch `155` | 155-host-url-tools-removed-and-signed-updates | CMakeLists.txt, Kconfig.projbuild, mcp_server.cc, ota.cc and 2 more |
| patch `156` | 156-refuse-keys-in-images | CMakeLists.txt |
| patch `157` | 157-ca-bundle-no-public-roots | no-public-roots.pem |
| patch `158` | 158-vendor-update-url-empty-and-dead-modem-dependency | idf_component.yml, Kconfig.projbuild |
| patch `159` | 159-wireless-update-from-paired-host | Kconfig.projbuild, hal_mcp.cpp, maipai_update.cc, maipai_update.h and 4 more |
| patch `160` | 160-first-boot-rollback | hal.cpp, maipai_update.cc, maipai_update.h |
| patch `FM01` | FM01-first-boot-trial | hal.cpp, maipai_update.cc, maipai_update.h, maipai_update_core.h |
| patch `UX04` | UX04-update-cover | hal_bridge.h, stackchan_display.cc, stackchan_display.h |
| patch `UX09` | UX09-update-refused-says-what-to-do | stackchan_display.cc |
| patch `SF06` | SF06-update-screen-calls | maipai_update.cc |
| patch `SF25` | SF25-signed-update-header-and-build-number | maipai_update.cc, maipai_updatehdr_core.h, maipai_version.cc, ota.cc |
| patch `SF37` | SF37-compiled-build-floor | Kconfig.projbuild, maipai_updatehdr_core.h, maipai_version.cc, ota.cc |
| patch `SF40` | SF40-update-refusals-say-what-to-do | ota.cc, update_verify.cc |
| patch `SF41` | SF41-update-board-id | Kconfig.projbuild, maipai_updatehdr_core.h, ota.cc |
| patch `SF110` | SF110-cloudtest-numeric-version | maipai_ota_version_core.h, mcp_server.cc, ota.cc |
| patch `SF186` | SF186-restart-camera-release | stackchan.cc |
| patch `SF207` | SF207-park-camera-tool | hal_bridge.h, stackchan.cc, maipai_capture.cc |
| patch `SF219` | SF219-ota-trial-loop-alive | maipai_update.cc |
| patch `FM06` | FM06-dev-image-needs-the-host | Kconfig.projbuild, maipai_update.cc, maipai_update_core.h |
| patch `UP01` | UP01-trial-needs-host | maipai_update_core.h |
| patch `SF265` | SF265-failed-update-closes-its-flash-writer | maipai_otahandle_core.h, ota.cc |

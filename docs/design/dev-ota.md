# Dev OTA: flash a dev image over the air, no esptool resets (design, 2026-11-21)

Placement: host tooling (lab and dev only). Verdict: PORT most of it, REBUILD the gate and the signing step. The host already pushes an app image to a running unit; what is missing is the dev path around it.

## What exists

- **The unit's tool** `self.firmware.update {url, sha256, size, version}` (firmware patch 159, rebuilt on 155): the unit fetches one image from the paired host's own address only, checks a detached Ed25519 signature (patch 159; the signed 56 + 64 byte update header with a build number is patch SF25, the Home path) against the public key built into its software (`CONFIG_STACKCHAN_UPDATE_PUBKEY`), writes the inactive OTA slot and answers `started` or a plain reason. It pushes events `firmware_update_started`, `_progress`, `_done`, `_failed`, `_validated`, `_rolled_back`.
- **The host push** `live_units.push` serves the image and its `.sig` once each (`voice.serve_firmware_once`) and calls the tool. It is reached by `POST /api/stackchan/unit/<id>/update {"confirm": true}` (Settings > Updates) and by `stackchan update --unit ID`.
- **The release check** `updater.load_release` verifies a signed release folder (manifest signature with `[update] trusted_key`, preset, sizes and hashes, the 20 percent slot rule, the `.sig` beside the app image). `scripts/make-dev-release.sh` builds such a folder from a finished firmware build and signs it with the dev key in `~/.config/maipai/dev-release/` (outside the repo); `run-host-lab.sh` picks up `[update] source` and `trusted_key`. The lab host serves the dev folder; the live host refuses it.
- **Watching:** `FirmwareUpdater.on_unit_event` (Home path) and `behavior.firmware_updater` see the `firmware_update_*` events; `self.version.get` (uptime, tag, `reset_reason`) and `self.system.crash_info` (SF200) say what booted.

## What is missing for "update the robot to dev image X"

1. **A gate that blocks a same-version image.** `update_over_air` refuses unless the release version is newer than the unit's (`is_newer`). A dev image reuses the version string (`1.6.2-maipai.1`): the gate must compare the dev build number (the counter `make-dev-release.sh` writes), or be skipped by an explicit dev flag.
2. **An app-only image path.** `make-dev-release.sh` needs a whole build directory (`flasher_args.json`, bootloader, partitions). A dev OTA needs `app.bin` + a signature only: a small script `scripts/dev-ota-sign.py <app.bin> [--build N]` that writes `<name>.bin`, `.bin.sig` (and the 120 byte header package if the unit's update client wants it) into a lab folder, signing out of process with the dev key (the host never holds a signing key, as for packs). The 20 percent slot rule is skipped for it (no partition table); the unit's own slot check stays.
3. **A lab route** `POST /api/stackchan/unit/<id>/dev/ota {"folder": "<signed dev folder>", "build": N}` (same gate as the other dev routes: `MAIPAI_DEV_UNIT_TOOLS=1`, local admin, a paired robot): checks the pair against the dev public key, refuses an image whose build number is not above the one the host last served, then calls the existing push.
4. **A result view** `GET .../dev/ota/status`: the last `firmware_update_*` event, the time, then (after the unit reboots and reconnects) `version.get` (tag, uptime, `reset_reason`) and `crash_info` in one answer, with the plain verdict "installed and running", "rolled back", "failed: why" or "still downloading N percent".
5. **The unit side to confirm with firmware:** the dev image carries the dev public key (signed packs already work on SF185 and later, so it should), accepts the detached signature or needs the header package, accepts an app-only `.bin` with no `.sig` size surprises, and keeps its rollback on a failed boot.

## Host work

Sign script and tests 1 h; the dev route with the build-number gate and tests 2 h; the status route 1.5 h; doc and a lab check against the virtual unit 0.5 h: about 5 hours, built in small local-lane pieces once firmware confirms point 5. Nothing here touches the live host or the release key.

## Unit-side facts from firmware (2026-11-21, source ota.cc SF25 and maipai_update.cc)

- **Three files.** The unit fetches the app-only `.bin`, `<url>.hdr` (56 bytes: build number, length, SHA-256 of the image, board id `m5cores3`) and `<url>.hdr.sig` (64-byte Ed25519 over the header). The header binds the image, so a detached signature of the image alone does not work. `scripts/dev-ota-sign.py` writes `.bin`, `.hdr` and `.hdr.sig` (and the older detached `.sig` as a courtesy); the host serves the 120 byte package as the two header files, never the detached signature alone.
- **Build number.** It must exceed max(the robot's saved minimum build, `CONFIG_MAIPAI_FW_BUILD` which is 0 in dev images). Scheme: build = 10000 + 10 x SF + n, with n from 0 to 9 per delivery of the same SF (SF208 first delivery = 10080), strictly increasing. The saved minimum rises only after the new image is confirmed. Pass it with `--build`; the shared counter is only a fallback.
- **Preconditions the status shows** (and the route checks before pushing): the robot is idle, battery at least 40 percent or charging (the refusal tells the person to plug in the USB power cable), the image is at most 80 percent of the 5,177,344 byte slot (0x4f0000, 4,141,875 bytes: the unit's rule is image <= slot - slot/5), and the version string differs from the running one (the host sends `dev-<build>`).
- **Rollback.** First-boot trial: the new image must reach the host within 120 s or run 60 s without a crash, otherwise the robot rolls back by itself. Events: `firmware_update_started`, `_progress`, `_done`, `_validated`, `_rolled_back`, `_failed`.
- **Slot rule.** After the first OTA the running slot is `ota_1`. An esptool app write to `0x20000` will not boot unless the OTA data points there, so esptool app writes are recovery only.
- **First delivery:** SF208 and SF213 together (persistent first frame), when firmware has both.

## Build a dev image
- Always build with the developer update key: `FW_DEV_PUBKEY=<64 lowercase hex Ed25519 public key> FW_BUILD=<build number> bash scripts/fw-build.sh TREE nofont`. An image built without `FW_DEV_PUBKEY` has an empty update key: it refuses later signed updates and signed assets, and only a USB write recovers it. `FW_BUILD` sets `CONFIG_MAIPAI_FW_BUILD` (see the build-number rule above).
- A build with the key writes a `DEV-KEY-BUILD` marker into the build folder, and `scripts/release.sh` refuses that folder, so a dev key never ships. The key change forces a fresh configure.
- Make the hex key with a tool that reads Ed25519 (for example Python `cryptography`; the system LibreSSL cannot).

## Logs without serial (patch FM07, 2026-11-23)

- A dev image (built with the developer key by `scripts/fw-ship-dev.sh`) keeps the last 48 KB of log text in PSRAM and answers `self.logs.read {from, lines}`. A release image has neither: the ring and the tool sit behind `CONFIG_MAIPAI_DEV_LOGS`, which only `scripts/fw-build.sh` sets with `FW_DEV_PUBKEY`. A release built with and without the patch has the same size (4,047,216 bytes) and no `self.logs.read` string; `host/tests/test_dev_logs.py` checks the option, the overlays and the build script.
- Read it: `stackchan logs [--unit ID] [--lines 200]`, or `GET /api/stackchan/unit/<id>/dev/logs?lines=200` on the lab host (`MAIPAI_DEV_UNIT_TOOLS=1`, local admin). The lab host answers only on its own computer's address, so from another machine on the home network open a tunnel (`ssh -L 9782:127.0.0.1:9782 <host computer>`) and keep the default address, or set `MAIPAI_LAB_URL` to the tunnel's end.
- Cost in a dev image: 49,152 bytes of PSRAM, about 4.4 KB of image (4,051,648 against 4,047,216 bytes), no internal RAM beyond a 256 byte line buffer on the logging task's stack and a few small statics. A line is dropped, never waited for, when the ring is busy.

## Every update reports itself (step 24, 2026-11-23)

`GET /api/stackchan/unit/<id>/dev/ota/status?report=1` adds a `report`: what the robot says it runs (version, build, slot), its restart reason and uptime, the crash summary (kept in flash, so it survives a rollback), and its last 60 log lines. `scripts/fw-ship-dev.sh` saves it to `.runs/fw-ship-dev-<build>.report.txt` after every update and prints the verdict, crash line and last log lines on any result that is not "validated", so a failed update needs no second command. Limits, stated plainly: the log ring lives in RAM, so after a rollback the log lines are the old image's, not the failed image's (the crash summary is the failed image's evidence); the boot counter of the first-boot trial is cleared when an image is kept, so no boot count is reported.

## See the robot remotely (step 25, patch FM08, 2026-11-23)

- `stackchan look [--unit ID] [--out-dir DIR]` reads the robot's screen (the devcapture tools, patch SF177) and its camera picture (`self.camera.snap_begin`, `snap_piece`, `snap_end`, patch FM08) over the paired link and saves them side by side in one PNG under `~/stackchan-models/looks/` (mode 600; never inside the repository, because it is the household's picture). The lab host route `POST /api/stackchan/unit/<id>/dev/look` returns both as base64 PNG and stores nothing. If one of the two fails (for example the camera while a privacy look is on) the other still comes back and the CLI prints why.
- On the robot: the camera tool exists only in dev images (`CONFIG_MAIPAI_DEV_LOOK`, set by `scripts/fw-build.sh` with `FW_DEV_PUBKEY`), is refused while a mute, vision-off or quiet look is on, shows the camera-on cue before reading, holds the picture in PSRAM for at most 60 seconds and never saves it. A release image has no tool and no buffer.
- `scripts/fw-ship-dev.sh` now builds the `devcapture` kind by default (the shipped kind plus the screen capture): 4,082,304 bytes, under the 4,141,876 byte over-the-air limit. Use `--kind nofont` for the plain kind.
- Measured 2026-11-23 on the bench robot (the boot log line `MCP-HEAP: after start`): internal free 180,371 bytes with the log ring only (nofont kind) and 180,099 with ring, snapshot and screen capture (devcapture kind); largest internal block 73,728 in both. PSRAM: 49,152 bytes for the ring, plus 153,600 bytes while a snapshot is held (at most 60 seconds). The full memory gate (`scripts/fw-stress.py`) needs the cable today and was not run; step 26 gives it a link mode. A release built with and without patches FM07 and FM08 is the same size (4,047,216 bytes) and has neither tool name.
- Not confirmed on the bench: a lit scene. At the time of the test the camera picture was flat and dark (average brightness 9 of 255), so the pipeline is proven end to end (frame, pieces, picture, privacy cue on screen) but a head move could not be judged. `stackchan look` prints a warning for a flat dark picture. The refusal during a privacy look is covered by the code path and a test of the patch text, not by a live mute.

## Bench and gate scripts over the link (step 26, 2026-11-23)

`MAIPAI_LINK=1` (with `MAIPAI_DEV_UNIT`, and `MAIPAI_LAB_URL` through a tunnel from another machine) sends the bench scripts through the lab host instead of the cable (`scripts/fw_link.py`). The image is loaded by `scripts/fw-ship-dev.sh`, never by esptool.

| Script | Over the link | What stays on the cable |
| --- | --- | --- |
| `bench-train.py ... --link` | tool checks, memory gate (from `self.version.get`), restarts (an uptime that goes back), crash (a new crash summary), the silent state; manifest `scripts/bench-trains/link-gate.json` | face snapshot rows, screen goldens while the robot is muted (the capture is refused), bench-only tools, flashing the assets partition |
| `fw-stress.py` | memory numbers every 10 s, dev log ring lines, restarts, host-call drive (`MAIPAI_STRESS_QUIET=1` skips sounds and dances) | task stack margins and serial reset lines (they need the bench image's memory line) |
| `fw-serial.py tool` and `snap` | any allowed tool; `snap` reads the screen with the devcapture tools | `serve`, the face snapshot rows |
| `fw-power-run.py` | works through `fw-serial.py tool` (needs the bench power tool in the image) | the power measurement itself on a bench image |
| `fw-detect-bench.py` | works through `fw-serial.py` when the image has the face detect tools (experiment image) | the experiment image is not a dev update image |
| `fw-voice-bench.py` | nothing: it plays audio at the robot and reads the serial console | the whole script (it says so and exits 3) |

The lab route `dev/tool` now also accepts `self.privacy.get`/`set`, `self.audio.sound_info`, `self.audio.set_sound_policy`, `self.audio_speaker.set_volume`, `self.screen.set_brightness`, `self.logs.read` and the `self.bench.`, `self.look.`, `self.page.` and `self.banner.` families (lab switch and local admin only, as before).

Measured on the bench robot over the link, cable unused, 150 s quiet runs of `fw-stress.py`, devcapture kind:

| Image | internal free (median) | internal min | largest block (median) | PSRAM min | Gate |
| --- | --- | --- | --- | --- | --- |
| FM06 only (build 12507) | 81,041 | 39,828 | 38,912 | 6,910,188 | PASS |
| FM06, FM07, FM08 (build 12508) | 80,577 | 39,828 | 36,864 | 6,857,672 | PASS |

The log ring and the snapshot buffer cost 464 bytes of internal RAM at the median and 52,516 bytes of PSRAM at the low point. One earlier run, started right after a gate train that left the robot in another state, read 55,949 free and failed the fragmentation line (0.45 against 0.5): the numbers depend on what the robot shows, so compare runs from the same starting state. `bench-train.py --link` on `link-gate.json`: memory gate PASS (free 57,671, min 33,484, largest block 25,600), no panic, no restart; that train leaves the robot muted at volume 0, as the cable train does.

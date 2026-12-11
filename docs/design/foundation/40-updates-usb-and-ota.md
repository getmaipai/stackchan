# 40 Updates: USB, over the air, rollback

Placement: unit firmware layer 1 (foundation) plus host tooling. Verdict: PORT the logic (all of it is built and host-tested), REBUILD only the container: our update files move to the layer 1 source folder (`firmware/src/foundation/`), and the stock update class keeps one seam.

Ported patches: 155, 156, 157, 158, 159, 160, FM01, SF25, SF37, SF41, SF40 and UX09 (refusals say what to do), SF218 (build id in the version), SF219 (trial loop alive), UX04 (update cover), 007 and SF110 (identity). Seam: the stock OTA file calls `mp_update_check_header()` and `mp_update_trial_*()`; nothing else in it is ours.

## Version identity

Every image answers `self.version.get` and the hello with these fields. A crash report, a boot event and an update report carry the same `elf` word, so an address always meets its own build.

| Field | Example | Source |
|---|---|---|
| `version` | `1.6.2-maipai.1` | product version (SemVer), one for host and firmware |
| `fw_build` | `12508` | `CONFIG_MAIPAI_FW_BUILD`; dev builds use 10000 + 10 x SF + n |
| `elf` | first 9 hex of the ELF SHA-256 | SF218 |
| `board` | `m5cores3` | `CONFIG_MAIPAI_BOARD_ID` (SF41) |
| `kind` | `shipped`, `nofont`, `devcapture`, `bench`, `debug` | build script |
| `layer` | `5` | new: `CONFIG_MAIPAI_LAYER` (0 to 5), the highest layer compiled in |
| `dev_key` | `1` when the developer update key is built in | `DEV-KEY-BUILD` marker |

**Build store (new, phase 0).** `scripts/fw-build.sh` copies the ELF, the map file, `sdkconfig` and the source hash of every build to `~/stackchan-builds/<elf>/` (outside the repo, never pruned for a build that ran on a robot). A build that cannot write the store fails with "The build could not save its debug file to ~/stackchan-builds; free disk space and build again." Without this, app addresses in a crash cannot be decoded (the 2026-11-23 decode needed three guesses).

## Signed image format

An update is three files served by the paired host: `app.bin`, `app.bin.hdr` (56 bytes) and `app.bin.hdr.sig` (64 byte Ed25519 over the header). The release key signs the header; the header binds the image.

| Bytes | Field | Unit check (`maipai_updatehdr_core.h`) |
|---|---|---|
| 0 to 7 | magic `MPUH1` and three zero bytes | refuse on mismatch |
| 8 to 11 | build number, little endian | above max(saved `mp_update/minbuild`, compiled `CONFIG_MAIPAI_FW_BUILD`), not zero, at most 2147483647 |
| 12 to 15 | image length | equals the bytes received |
| 16 to 47 | SHA-256 of the image | streamed while writing |
| 48 to 55 | board id, ASCII padded with zeros | equals the unit's id; all zero is refused |

A release folder (from `scripts/release.sh`) also holds `flash-manifest.json` (signed; part offsets, files, SHA-256), the detached `.sig`, `unit-version.json` and the public key. `release.sh` refuses a folder with the `DEV-KEY-BUILD` marker. Patch 156 fails any build whose images hold a key-shaped value.

## Flash layout and the slot rule

16 MB flash: `nvs` 0x9000 (16 KB), `otadata` 0xd000, `ota_0` 0x20000 and `ota_1` (0x4f0000 = 5,177,344 bytes each), `assets` 0xA00000 (0x5F0000, one copy, not A/B), `coredump` 0xFF0000 (64 KB).
An image may use at most 80 percent of a slot: 4,141,875 bytes. The `devcapture` kind is 4,082,304 bytes today, 59 KB under the line. New rule: each layer has a flash budget in the memory table, and the build fails when the image passes 3,900,000 bytes (the warning line) without a written reason in the build notes.

## Over the air: one path for every sender

The lab host, the release host and MaiPai Home all use the same unit tool, `self.firmware.update {url, sha256, size, version}`. The unit fetches only from the address of the host it is paired with.

1. **Host checks** (host code, `updater.load_release`): signed release folder, board, slot rule, newer build. Dev path: `scripts/fw-ship-dev.sh` and `POST .../dev/ota` (lab switch, local admin).
2. **Host serves** each file once, at a one-time address, for at most 10 minutes.
3. **Unit preconditions**, each refused with one plain sentence to the host and a log line: not the paired host; not idle; battery under 40 percent and not charging ("Charge the robot first."); version text equal to the running one; image over the slot rule; header, signature, board or build floor wrong.
4. **Write**: stream into the inactive slot while hashing, check length and hash against the signed header, and only then set the boot slot. Events: `firmware_update_started`, `_progress` (every 10 percent), `_done` or `_failed` with the reason. The update cover shows the percent.
5. **First boot trial** (FM01, rule in `maipai_update_core.h`): the app marks the image good for the boot loader at once and keeps its own trial in `fwtrial`. A crash before the camera settles (2 s after board init) is a free pass, three at most. A later crash is a strike; the second strike rolls back. A power loss or a software restart counts for nothing. A trial still open at 120 s (`MUC_STALL_AFTER_S`) rolls back from a timer outside the main loop. SF219 refreshes the "main loop alive" proof through a job on the main loop.
6. **Keep**: the trial ends good, `minbuild` rises to the new build, `firmware_update_validated` goes to the host, and `fw-ship-dev.sh` saves the report (version, slot, restart reason, crash summary, last 60 log lines).

**Change in this design (one lane unit).** Today the trial also keeps an image after 60 s with no host and no crash (the "quiet" path, for trips). Every pending image came from the host seconds earlier, so an image that breaks the host link would be kept. New rule: the trial needs the host link; it waits 120 s on the home network and 300 s when the travel route is in use, then rolls back with `why=no_host`.

**Home.** Home's update sender must publish `.hdr` and `.hdr.sig` beside the image; until then the unit refuses Home updates with "no valid signature file". This is Home's work; the unit needs no change.

## USB flashing and recovery

USB is for the first install and for recovery only. A USB reset can leave the robot stuck at power on (boot code 0x3f, flash not answering, GPIO45 high, seen four times 2026-11-20 and 21); software restarts never did.

- **First install**: the browser installer checks every part's SHA-256 and the manifest signature against `trusted-keys.json`, then writes bootloader, partition table, `otadata` (initial, so `ota_0` boots), app, assets and the provisioning record at 0x9000 (see 50). A USB image is never pending: no trial.
- **Before any USB write to a robot that ran updates**: read `otadata` first (the running slot may be `ota_1`), call `self.system.park_camera` (SF207) and require `gpio45 == 0` in its answer, and never reset in the first 60 s after boot (the kit compose runs 17 to 50 s after boot).
- **Recovery ladder**, cheapest first: (1) wait 120 s for the automatic rollback; (2) software restart from the host; (3) cut all power for 10 s with the battery switch off (`scripts/robot-power-cycle.sh` when a switch is set up); (4) USB write of the last signed release, whole flash layout except `nvs`; (5) erase `nvs` too, which also erases pairing and Wi-Fi.
- The host keeps the last known-good signed release folder for (4).

## Failure modes

| What happens | What the unit does | What the person sees |
|---|---|---|
| Power lost during download | inactive slot half written, never set to boot; the next update overwrites it | nothing changes; the host says "The update stopped. Try again." |
| Power lost after the slot switch | boots the new image; trial runs as usual | normal boot, update cover until the face |
| New image crashes twice after the camera settles | rolls back; the old image reports the new image's crash (summary kept in flash, SF218) | "Update rolled back" on the host with the crash line |
| New image hangs | 120 s timer rolls back | same |
| New image runs but cannot reach the host | rolls back at 120 s (300 s travel) | same, `why=no_host` |
| Wrong key, board, build or size | refused before any write | the refusal sentence, in plain words |
| Assets in a format the image cannot read | the kit version gate (SF199) refuses the kit; the face falls back to the built-in kit (SF240) | the plain face; the host log names the kit version |
| Settings written by a new image, then a rollback | the old image ignores keys it does not know | nothing; settings changes are additive only |

Rules that keep rollback safe: NVS changes are additive (never rename or reuse a key in the release that reads it); the assets partition is single copy, so an app accepts the assets format of the previous release and of its own.

## Layer switches

Updates are layer 1 and always compiled in. `scripts/fw-build.sh` refuses `CONFIG_MAIPAI_LAYER` 0 for any image loaded on a robot: "An image without the update layer could never be updated again by air. Build with layer 1 on." Dev images add the developer key (`FW_DEV_PUBKEY`, required: an image without it refuses every later signed update and only USB recovers it). A release image is built with `FW_RELEASE_PUBKEY=<64 hex>`, the release public key (no dev options, no marker); without it the image refuses every signed update.

## Lane units (each 1 to 6 files with a test that fails first)

| Unit | Files | Failing test first |
|---|---|---|
| U40-1 build store | `scripts/fw-build.sh`, `scripts/fw-build-store.py` | `host/tests/test_build_store.py`: a fake build folder lands under `<store>/<elf>/` with ELF, map, sdkconfig; a full disk prints the plain error |
| U40-2 trial needs the host | `maipai_update_core.h` | `host/tests/firmware/update_core_test.c`: no host for 120 s rolls back with `no_host`; travel waits 300 s |
| U40-3 `layer` and `kind` in the version | version core, its tool | `version_core_test.c` reports `layer` from the compile flags |
| U40-4 layer 1 required | `scripts/fw-build.sh` | `host/tests/test_fw_build_layers.py`: layer 0 for a robot exits 2 with the sentence |
| U40-5 image size warning line | build memory report | test: a 3,900,001 byte fake image fails without a reason file |
| U40-6 round trip on the robot | `scripts/fw-update-roundtrip.sh` (new) | on unit, phase 2: OTA to N+1 (validated), OTA to a `bench` image that crashes at 30 s (rolled back, crash reported), back to N+2 |

## Tests that already exist and carry over

`update_core_test.c`, `updatehdr_core_test.c`, `updatefloor_core_test.c`, `ota_version_core_test.c`, `update_verify_check.cc`, `host/tests/test_stackchan_ota_unit.py` (stand-in unit with real Ed25519: good image kept, tampered refused, other key refused, bad first boot rolls back, unpaired host refused), `test_update_header_core.py`, `test_dev_logs.py`.
Phase 2 acceptance: one USB install, one OTA, one forced rollback, each with its saved report under `.runs/`.

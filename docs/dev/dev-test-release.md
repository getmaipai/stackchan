> Historical note: SF209 removed the installed style reader from firmware. Existing style assets can remain in the store, but current firmware does not apply them.

# Dev test release

## Screen capture (dev image only)

With `MAIPAI_DEV_UNIT_TOOLS=1`, a local administrator can POST `{"name":"..."}` to `/api/stackchan/unit/<id>/dev/capture` for a paired robot running the `devcapture` image. The PNG lands in `<lab data folder>/captures/` with private file permissions. It is the owner's screen and stays on this machine; the image is never returned by the route or served by a GET route.

A DEV TEST release lets the lab host flash a robot over USB before the real release key exists. It is signed with a development key that stays on this computer. It is never the release key, and the real release gate is untouched: `scripts/release.sh` without `--dev-key` still needs the owner's key listed in `flasher/trusted-keys.json`.

## Make one

1. Find a finished firmware build folder (it holds `flasher_args.json`).
2. Run `bash scripts/make-dev-release.sh --build-dir <that folder>`.
3. The first run makes the dev key in `~/.config/maipai/dev-release/` (folder mode 700, key mode 600). It is never put in the repository.
4. The release folder is written to `~/.config/maipai/dev-release/release/`. The script prints the two `[update]` lines the lab host uses. Older folders are moved aside, never deleted.

The folder carries `DEV-TEST-RELEASE.txt` and `TEST-KEY-NOT-FOR-RELEASE.txt`. The install page and the dashboard say "Development build, signed with a test key" when they see either file.

## Use it on the lab host

`bash scripts/run-host-lab.sh --keep-data` notices the folder. It gives the lab its own copy of `robot.toml` (under the lab data folder, mode 600) with an `[update]` section that points at the folder and at the dev public key, and starts the host with `MAIPAI_ROBOT_TOML` set to that copy. The live `~/.config/maipai/robot.toml` is never edited. Open `/install` or the USB route in the lab; the release check shows the version.

## Face kit in the dev release

A face kit pack is a signed kind of asset, so the robot refuses it without a signature its software can check. `scripts/make-dev-release.sh` runs `scripts/sign-kit-assets.py` with the same dev key and writes `kits/face_kit.mab`, `.mah` and `.mah.sig` (the vendored pack, its 128 byte header and the Ed25519 signature over the header) next to the release files.

**The robot must trust the dev key.** It checks assets with the key built into its software (`CONFIG_STACKCHAN_UPDATE_PUBKEY`, the same key that vouches for updates). Found 2026-11-20: the build-11 app image (b158) carries no such key, so the robot refuses every signed asset and the person sees "The robot will not accept the face kit yet". Firmware ask: build the dev image with `CONFIG_STACKCHAN_UPDATE_PUBKEY` set to the dev public key (`openssl pkey -pubin` of `release/release-key.pub.pem`, 64 hex characters; the public key is safe to share). Until then the Personalize page says so in plain words. A real release signs the face kit with the release key the same way (`release.sh` adds the call when the real key exists; not done here).

## Telling the robot an adoption starts (firmware SF164, build b159 and later)

Before the flash starts, the installer sends the Improv vendor request `0xF2` over the cable (`improv_scan.announce_adopting`, called from the first step of the install job in `install_flash.py`). A robot with that firmware answers "adopting" and shows its Adopting screen, held for 10 minutes. It opens the port, so the robot restarts once and the host waits about 2.5 seconds before it asks; the answer is read for 3 seconds. A robot whose firmware does not know the request answers "unknown RPC" and the host ignores it; a silent robot, a refusal or a port that will not open are also ignored: the install always goes on, and the answer (`adopting`, `old_firmware`, `refused`, `no_answer`, `open_failed`) is only written to the host log. It never runs from the USB watch, never under the tests (the hardware guard `MAIPAI_NO_USB`), and `MAIPAI_ANNOUNCE_ADOPTING=0` turns it off. Tests: `test_improv_scan.py` (a fake Improv device) and `test_install_flash.py` (before the first esptool call, tolerant of old firmware and errors, off by switch).

## The local speech server

When `robot.toml` `[llm]` has `stt_url` or `tts_url` on `127.0.0.1` (the lab does: port 18001), a small program on this computer answers speech-to-text and text-to-speech (`~/stackchan-models/speech_server.py`: Moonshine and Piper). Nothing starts it after a reboot, and then the robot hears its wake word, the host opens the audio channel and every turn ends "speech-to-text ended (no_speech)" or "SttStreamError ... ConnectionError" (found 2026-11-20). `scripts/start-speech-server.sh` starts it when `robot.toml` points at this computer and nothing listens on that port; it leaves a port that already has a listener alone, never pattern-kills, records the pid in `~/stackchan-models/speech.pid` and logs to `~/stackchan-models/speech.log`. `scripts/run-host-lab.sh` and `scripts/restore-live-host.sh` call it before the host starts; `test_start_speech_server.py` covers it with a fake port and a stub command.

Risk, in one line: a launchd job for it would survive reboots and crashes, but a persistent job is a standing change to this computer, so it is not added without the owner's yes.

## The face kit pack as an asset (kind `kit`)

The first assembled-face demo is one pack item (MPK2, 19.6 KB), built by the firmware's `scripts/face-kit-pack.py` from the playground's `kit.json` and installed as an asset: signed with the dev key (Ed25519 over the 128 byte header, which holds the SHA-256 of the pack), sent with `self.assets.install` (header and signature), then the recipe goes through `self.character.set` (13 part ids, 17 colors, a state). Host side, in `host/maipai_body/kit_assets.py`:

- `sign_kit(pack, name, key_pem)` makes the header and the signature; `install_kit(call, unit, pack, key_pem)` sends them with `asset_transport` and says a refusal about the signature in plain words ("The robot will not accept the face kit yet..."); `set_character(call, unit, recipe)` passes the recipe through as the firmware defines it; `build_pack(kit_json)` calls the firmware's builder when `scripts/face-kit-pack.py` is in the checkout (it is on branch `fw/faces`, not on main yet) and says so plainly when it is not.
- `scripts/sign-kit-assets.py --key KEY.pem --out DIR --kit PACK.mpk2` signs a pack into `<name>.mab`, `.mah` and `.mah.sig` in DIR, with the same key.
- The kind's number is not written down here: `asset_transport.KINDS` now reads `schema/asset-kinds.json` (the one definition, in file order) and so knows `heard` (8) and `kit` as soon as the firmware's patch adds the row (the drift test ties that file to the unit's core). Until then `sign_kit` says "This host does not know the kit kind of item yet".
- Not invented here, to be filled in when the firmware defines them: the kit row of the schema (slots, size cap, trust `signed`) and the exact arguments of `self.character.set`.
- The robot accepts the signature only when its build carries the dev public key (`CONFIG_STACKCHAN_UPDATE_PUBKEY`); the dev image with it is the firmware ask above.

Tests: `test_kit_assets.py` (a real key pair, the host verifier, header and signature sent together, plain refusals, the script, the recipe call).

## Updating a dev robot over the air (no USB reset)

A USB reset after an esptool write has twice left the owner's robot unable to boot until it was unplugged (the flash did not answer, so the chip could not start). A dev robot should be updated over the air instead.

- The robot downloads the app image (`maipai-stackchan.bin`, app only) from the lab host, plus two small files next to it: `<image>.hdr` (56 bytes: build number, length, SHA-256 of the image, board id) and `<image>.hdr.sig` (64 bytes: an Ed25519 signature over the header). A dev image trusts the dev key, so a header signed with the dev key is accepted.
- The build number must be higher than the highest one the robot has confirmed. Use `build = 10000 + 10 * SF + n` (SF is the patch number of the image, n is 0 to 9 for a repeat), so every delivery is higher than the last.
- The robot checks first: it is idle, the battery is 40 percent or more (or it is charging), the image uses at most 80 percent of its slot, and the version text differs from the running one. If the battery is low the host says to charge the robot first.
- The robot writes the other slot and restarts. For the first 120 seconds it must reach the host or run 60 seconds without a crash, otherwise it goes back to the old image by itself. The host sees `firmware_update_started`, `firmware_update_progress`, `firmware_update_done`, then `firmware_update_validated` or `firmware_update_rolled_back` (or `firmware_update_failed` with a plain reason).
- The bootloader and the partition table are never changed by an update.

The slot rule: after the first update the robot runs from slot `ota_1`. A USB write to `0x20000` (slot `ota_0`) will not boot unless the `otadata` partition (`0xd000`) points at `ota_0`. USB app writes are for recovery only. Before one, read `otadata` and refuse to write the slot the robot is not set to boot.

## What it is not

- Not a release: no tag, no minisign key of the owner, no host wheel, and the folder says so.
- Not for the live host: the live host does not know the dev key, so it refuses this folder.
- To stop using it, delete `~/.config/maipai/dev-release/release/` (or move it) and restart the lab.

## Which build is in the lab, and the fallback

Every run of `bash scripts/make-dev-release.sh --build-dir <path>` writes the next build number and moves the previous folder aside as `release.old-<time>` next to it. Rerunning with an earlier build's path is the one-command fallback: for example the b151 set (`~/esp/stackchan-rebuild/dev-image-sf160/firmware/build-nofont`, scan off) makes build 10 again, and the set with the robot's own Wi-Fi scan switched on (b155 or newer) is the next build. The lab reads the folder on every request, so no restart is needed.

The robot's own Wi-Fi scan needs the firmware with the scan switched on. On a firmware without it the install wizard falls back to the computer's scan, then to typing the network name. `MAIPAI_ROBOT_WIFI_SCAN=0` turns the robot-side ask off.

## Local speech audio debugging

The lab host sets `MAIPAI_DEV_AUDIO_CAPTURE=1` and saves each audio turn sent to local speech-to-text under `~/stackchan-models/hostdata-lab/audio-debug/` (or `<MAIPAI_BOT_DATA_DIR>/audio-debug/`). Set `MAIPAI_DEV_AUDIO_DIR` to choose another folder outside the repository. Captures include the WAV and transcript/statistics JSON, including turns with an empty transcript; only the newest 20 are kept. This is the household's voice audio. It never leaves the machine through capture. Delete the folder when debugging is done. Use `scripts/replay-audio-debug.py <wav>` to send a clip to the configured local speech server.


## Face pack versions and the robot's software

A face kit pack carries its own version (the 16 bit number at byte 6 of the MPK2 header). The host reads the robot's `kit_max_version` (status or version answer, once its software has the field) and refuses a pack above it: "This robot's software cannot show this face pack yet. Update the robot's software first." Nothing is sent in that case. The robot erases every kit that is not the pack built into its software at boot, so only that pack is ever kept. After an install the host keeps, per robot, the pack version and the robot software it saw in `kit-installs.json` in the host data folder.

Every change of the pack bytes needs a new version byte. The robot keeps the pack it has, and the host installs its pack only when the robot's `kit_version` is below the pack's, so a changed pack with the same byte is never delivered: on 2026-11-21 the Big eyes pack kept version 11, a robot that held the earlier version 11 pack could not compose the Big eyes recipe, and the screen stayed black. The pack is version 12 now (`KIT_VERSION` in `scripts/face-kit-pack.py`; the unit's reader and the provisioning parser accept up to 12, patch SF240). `docs/design/kit-pack-versions.json` holds one SHA-256 per version and `host/tests/test_kit_pack_versions.py` fails when the pack changes without a new version and a new row. The unit also no longer shows nothing when its stored kit cannot compose the boot look: patch SF240 composes the base recipe from the kit embedded in the app image, reports `source` fallback and a plain `error` in `self.character.status`, keeps `kit_version` at the stored kit's version so the host installs its newer pack. A look the host sends with `self.character.set` is never replaced; its failure is the answer.

## Look check (lab only)

`GET /api/stackchan/unit/<id>/look` (with `MAIPAI_DEV_UNIT_TOOLS=1`, this computer's admin, a paired robot) is read-only. It sends one read, `self.character.status`, and answers the look this host recorded (recipe, part ids, palette, pack version) next to what the robot reports, with `agree` true when the ids and palette match and a plain `note` saying what to do when they do not. A robot that is still drawing its face is not called a mismatch.

## Stale face data is erased at boot

The only face data a robot keeps is the kit built into its software. Once per boot, before the face is composed, it erases from its asset store every kit whose hash is not that pack, every style item, every look item and the saved first frames of a kit that went. The sectors are erased in flash and the older copies of the directory are erased too. Nothing is migrated or copied. Language, font, game, sound, phrase and pantry items are not touched. The log line is `erased stale face data`; `self.assets.list` then shows one kit named `base-kit` with the hash of the built-in pack. The logic is `maipai_facepurge_core.h`, tested with a power cut at every flash step in `facepurge_core_test.c`.

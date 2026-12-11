# Install flash: the host writes the robot over USB

Code: `host/maipai_body/install_flash.py`. Routes: the `/api/stackchan/install/` block in `host/maipai_body/settings_page.py`. Per-robot record: `host/maipai_body/install_records.py`. Tests: `host/tests/test_install_flash.py`, `host/tests/test_install_watch.py`, `host/tests/test_pairing_expect.py`, `host/tests/test_tool_parity.py`. Design: [install-wizard](../design/install-wizard.md).

## What it does

`FlashService` lists USB serial ports, checks the signed release, and runs one install job at a time.

| Call | Result |
| --- | --- |
| `GET /api/stackchan/install/ports` | `{ports:[{path, description, vid, pid, likely_robot}]}`, plus `error` when none is found |
| `GET /api/stackchan/install/release` | `{version, ok, error?}` for the release in `robot.toml` `[update] source` |
| `GET /api/stackchan/install/watch` | `{state: none\|new\|known\|other\|bootloader\|unreadable, port?, description?, chip_id?, robot?:{device_id, name}}`; `error` is added when esptool is missing, `busy` while an install holds the port |
| `GET /api/stackchan/install/records` | `{robots:[record]}`: name, name_index, character, lang, brain, away, ssids, host, version, time, remember_wifi. No password, no key |
| `POST /api/stackchan/install/records/<id>/forget` | removes the record and any remembered Wi-Fi password; `{forgotten:true}` or 404 |
| `POST /api/stackchan/install/records/<id>/remember` | body `{remember_wifi:false}` deletes the remembered password; `true` is refused (the password is typed at install) |
| `POST /api/stackchan/install/flash` | body `{port, mode?, ssid, password, ssid2?, password2?, ssid3?, password3?, name?, name_index?, lang?, character?, brain?, hub?, tskey?, device_id?, confirm_erase?, remember_wifi?, away?, route?, old_firmware?}`; returns `{job}` |
| `GET /api/stackchan/install/flash/<job>` | `{stage, percent, done, error?:{message, fix}, warning?, canceled?, version, device_id?}` |
| `POST /api/stackchan/install/flash/<job>/cancel` | stops before the next stage |

All of them need the local administrator, like the other settings calls.

## Watch

One `chip-id` call (esptool, `--after no-reset`) for each newly appeared port, kept until the port disappears; a robot that could not be read is looked at again after `UNREADABLE_RETRY_S` (10 s). The device id is the MAC in lower case, the form `PairingStore._valid_id` accepts and the unit sends as `Device-Id`. A port with no StackChan USB id is `other` and costs no call. Only the USB-OTG ROM id (`303A:0002`) can be told apart as `bootloader`: firmware documents the same `303A:1001` for download mode on the built-in port, so that case reads as `new` or `known`, which starts the same flow.

## Modes

`new`: a robot this computer has no record of (a known one is refused: choose Rebuild or From scratch). `rebuild`: needs `device_id` and a record; takes name, character, language, brain, networks and name index from the record, the Wi-Fi password from the body (`password` null means not given, empty means open network) or from the remembered one; refuses when the robot on the cable has another id; an Away robot needs the key and hub again unless the body says `away:false`. `scratch`: like `new`, needs `confirm_erase:true`; the old pairing (`PairingStore.revoke`) and record go only after the flash succeeded.

After a good install the job pre-pairs the robot and saves the record (see Pre-pairing below). A failed, canceled or unplugged install does neither. Unplug mid-flash (the port left the list, or the tool says the device went away) ends with the `cable_out` message. A refused start answers 400 (409 for "Another install is running") with `{error, fix}`.

`route` is the brain route: `home`, `own`, `setup` (set up for me), `hosted`, or 0 to 3. Without it the brain label is read when it is one of those names.

## The job

1. Preparing: copy the release files into a private temp folder (mode 700) and verify the copy (signature against the trusted key, every size and SHA-256, the slot rule), so the bytes checked are the bytes written. Then build the settings image there.
2. Erasing: the NVS region, read from the release's own partition table.
3. Writing software: every part at its manifest offset (`updater.esptool_command`).
4. Writing settings: the generated NVS image at the NVS offset.
5. Restarting: `chip-id` with a hard reset. A failure here is a warning, not an error: the software is installed. The private folder is deleted here, before the job waits for anything.
6. Pairing: the same K and the token digest go into the pairing store, the per-robot record is saved (see below).
7. Connecting, Setting up, Hello (only when the host wired the robot hooks and the robot is pre-paired; see "After the flash").

Progress is read from esptool's `Writing at ... NN%` lines and mapped into the stage's band of one 0 to 100 bar (`STAGE_RANGE`). The temp folder is deleted in a `finally`.

## The settings record

Namespace `mp_prov`, version 1, exactly firmware's FINAL record (`docs/design/provisioning.md` on fw/faces, "Install = setup"), in firmware's order:

| Key | Type | Source |
| --- | --- | --- |
| `ver` | u8 | 1 |
| `ssid0..2`, `pass0..2` | string | the networks (an empty password is written as an empty string, as firmware's writer does) |
| `host` | string | `<lan ip>:<port>` from `host_address.py`, never typed |
| `name` | u8 | the name index 0 to 6 (the typed name stays in the host record) |
| `lang` | string | `en` or `es` |
| `hub`, `tskey` | string | both or neither |
| `pairkey` | blob (hex2bin) | K, 32 bytes from `secrets.token_bytes`, one per job |
| `mode` | u8 | the brain route 0 Home, 1 own, 2 set up for me, 3 hosted |
| `token` | string | the pairing token (`secrets.token_urlsafe(32)`, at most 131 characters), saved by the robot to `websocket/token` |
| `finish` | u8 | 1 only when `name`, `lang` and `mode` are all present. The wizard shows the privacy notice before it starts the job, because the robot skips its first-run screens |

No `done` key: the robot sets it. `validate_record` holds firmware's rules (in bytes, like the firmware core). One deliberate difference: firmware's writer refuses a value with a comma, the host writes the CSV with the `csv` module (which quotes it) and the generator reads it back, so a Wi-Fi name with a comma works. `tests/test_install_watch.py` carries firmware's case table, and when `scripts/make-provisioning-image.py` is reachable (`git show origin/fw/faces:...`, set `MAIPAI_FIRMWARE_REPO` for another checkout) it builds the same spec with both writers and compares the rows, the accept or refuse answer for each case, and the image bytes. The test skips when the script is not reachable. NVS offset 0x9000 and size 0x4000 come from the release's partition table (fallback constants). The generator is ESP-IDF's `nvs_partition_gen` through `build_nvs_image`, the same one `xiaozhi/provision.py` uses.

## Pre-pairing

The cable is the proof the person holds the robot, so the host pairs the robot itself:

1. The job makes K and the token (`_Pair`, held only by the job, printed as `<secret>`, cleared right after the pairing step) and writes both into the record.
2. After the flash succeeded, `PairingStore.adopt_prepaired(device_id, K, sha256(token))` stores one record: K for the first-frame proof and the encrypted link, the token digest for the Bearer check, link policy `allowed` (plain until the encrypted link is switched on, as after any pairing). `store_link_key` drops the token digest and `adopt_device` replaces the whole record, so neither alone could hold both.
3. The robot makes its own Client-Id and the host has not seen it, so the record starts `client_pending`. `PairingStore.authorize` binds the Client-Id on the first connection that presents the right token, then the record is a normal one. Until then `authorize_link` refuses an empty Client-Id. (Unit-side alternative: firmware could add the board UUID to the record; then the host would store it up front.)
4. Nothing is stored when the flash failed, was canceled or the cable came out. A Rebuild writes a new K and token and replaces the old pairing. From scratch revokes the old pairing first.
5. K, the token and the Wi-Fi password never reach a log line, a response, an error, the job object or a file left after the job. The CSV is deleted as soon as the image exists, the private folder (mode 700, files mode 600) is deleted before the job waits for the robot, and only the token's digest is in `stackchan-pairing.json`.

## After the flash

When the host wired the hooks (`online`, `apply_character`, `call_tool`; the route block in `settings_page.py` does) and the robot is pre-paired, the job goes on:

| Stage | Does | If it fails |
| --- | --- | --- |
| `Connecting` | polls `online(device_id)` once a second for about two minutes (the robot is listed and online) | "The robot did not connect. Check the Wi-Fi name and password, then try again." The pairing and record of this attempt are removed so a new install starts clean |
| `Setting up` | installs the character's kit face over the paired link (`CharacterService.use`), then calls the robot tool `self.adoption.finish` (no arguments, returns true) | the kit face failing is a warning ("... its face was not installed. Pick the character again on the Look page.") and the job goes on; a `finish` that raises or does not answer true ends with "The robot did not finish setting up. Press Try again." The flash, the pairing and the record stay |
| `Hello` | the job is done at 100 percent | |

`self.adoption.finish` is in `HOST_HALF_ONLY` (`tool_parity.py`) until a firmware patch defines it. The raw tool answer is read, not UnitExtras' dict view (a tool that returns true gives `True`, which that view drops). Cancel works while the job waits and does not undo the flash. Without the hooks (the unit tests) the job still ends at `Restarting`.

## Flashing with the live host paired (2026-12-01)

The bench robot can stay paired to the live host (login job `com.maipai.stackchan-host`, data `~/stackchan-models/hostdata`); the robot's daily use (voice and AI) needs no lab host. The robot dials the host at the address in its settings, port 8765, so the live host must listen on the defaults: `~/.config/maipai/stackchan-host.env` carries no `MAIPAI_XIAOZHI_PORT` or `MAIPAI_STACKCHAN_AVATAR_PORT` line (a copy with the old 18765 and 18766 ports is kept beside it as `.bak-18765-20261201`).

To move a lab-paired robot to the live host: hold the robot lease, copy that robot's entry from the lab `stackchan-pairing.json` into the live one (back it up first), then run `scripts/restore-live-host.sh`. Same key and token, so the robot reconnects with no reflash.

Remaining constraint (measured 2026-12-01): the live host cannot take dev pushes. The dev endpoints (`dev/ota`, `self.*` tool calls, `dev/logs`, `look`) exist only when the host runs with `MAIPAI_DEV_UNIT_TOOLS=1`, and OTA needs the lab `robot.toml` `[update]` section; the live host has neither and answers "That unit is not paired". Lab and live share ports 9782 and 8765, so only one runs. For a flash and measure session: hold the lease, `scripts/run-host-lab.sh --keep-data`, push, then `scripts/restore-live-host.sh`.

## LEGACY: robots on old firmware

Firmware older than the record's `pairkey` cannot hold K. The job then writes only the old keys (`ver`, `ssid`, `pass`, `host`, `name`, `lang`, `hub`, `tskey`), skips the post-flash steps and calls `PairingStore.expect_device(id, 900)`: the robot's first pairing request inside 15 minutes is approved with no digits, once, for that id only. It is off by default. It turns on with the job option `old_firmware: true`, or when the release's `unit-version.json` says `"record_pairkey": false` (a missing or unreadable file means the firmware reads `pairkey`). Also LEGACY and kept only for such robots: the host's digit exchange (`UnitExtras.pair_start` and the `pair-start` settings route, which call the robot tool `self.link.pair`), the code-entry route and the sealed-key, proof and forget code. The install job itself never calls `self.link.pair`; a test checks that. The Away wizard no longer offers digits: its step 0 says "Needs the robot adopted. Plug it in with the USB cable." with a "Show me how" button that goes to Home.

## The per-robot record

`install-records.json` in the host data dir (the directory of the pairing file, `MAIPAI_BOT_DATA_DIR`), mode 600, one entry per robot id. No password and no key. When "Remember my Wi-Fi password on this computer" is ticked (default off) the password goes to `install-wifi.json` (mode 600, created only then, deleted when unticked or the robot is forgotten). The host has no other credential store, so this file follows the pairing file's private-file rule.

## Secrets

The password goes from the request into a one-use holder, is written to a mode 600 CSV in the private folder, and the CSV is deleted as soon as the image exists, before esptool starts. The job object, logs, errors and responses never hold it. Tool output is never shown: `classify_failure` turns the last esptool lines into one of the plain messages in `MESSAGES`, and exceptions from the builder are replaced by a fixed message, because a generator error can quote its input.

## Errors for a robot that does not show up

`BOOTLOADER_HELP` is the one sentence: "If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again." The `bootloader_needed` and `chip_unreadable` errors use it. Confirm it with a photo of the real robot at the first real flash.

## esptool

GPL-2.0-or-later, so it is an optional extra (`pip install "maipai-bot[flash]"`, or `esptool>=5,<6`), never copied here, and run as its own process (`python -m esptool`). It is listed in `THIRD-PARTY.md`. Without it the start call says what to install.

## Tables to confirm with firmware

`APP_USB_IDS`, `BOOTLOADER_USB_IDS`, `NVS_OFFSET` and `NVS_SIZE` (fallbacks only), `RECORD_NAMESPACE`, `RECORD_VERSION` and the key names in `settings_rows`, all at the top of the file or in one function.

## Tests

`cd host && .venv/bin/python -m pytest -q tests/test_install_flash.py tests/test_install_watch.py tests/test_pairing_expect.py tests/test_tool_parity.py`. Fake port list, fake esptool runner and fake NVS builder; the real generator and the real runner (against a stand-in esptool package) each have one test. Nothing needs a robot.

## The watch is read-only

The watch reads the robot's id from its USB serial number and never opens the port or runs esptool, because opening the port resets the robot into download mode. esptool runs only inside an install job. Tests cannot open a real port: see `hardware_allowed()` in `install_flash.py` and `docs/design/install-wizard.md`.

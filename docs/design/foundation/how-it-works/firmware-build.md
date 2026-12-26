# How it works: Firmware build and patch order

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `firmware-build`. Systems: none. Status: shipped. Checked against the code of 2026-11-25.

The firmware is not stored as source. We store two pinned upstream commits and 551 patches. `scripts/fw-rebuild.sh TREE` downloads both bases, then applies every patch named in `firmware/patches/ORDER`, in that order, with `git apply`. A patch that fails stops the replay. `scripts/fw-build.sh TREE KIND` then builds one image: it picks the config files for the kind, runs the key check, the eFuse check and the size gate, and prints `BUILD OK`. The final tree in `~/esp/stackchan-rebuild/<name>/firmware/` is the truth about what the code does. A patch only says what it meant.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Pinned bases: outer commit `28b9f0c8`, nested tree commit `49b4380b` | none (tooling) | `firmware/BASE`, `scripts/fw-rebuild.sh:29-50` | shipped | none on the unit: the bases are not reported. On the computer: `sed -n 1,6p firmware/BASE` |
| Replay of `ORDER`: 551 rows, one patch each, no comment rows. Refuses a TREE folder that exists. Strips each patch to its first `diff --git` or `---` line, so header lines never reach `git apply`. `--compile-every N` builds after every Nth patch | none (tooling) | `firmware/patches/ORDER`, `scripts/fw-rebuild.sh:27-73` | shipped | none on the unit. On the computer: `python3 scripts/fw-patch-check.py --lists-only` (changes nothing; prints `lists ok (551 patches)`) |
| Fast replay check, no build: applies the list in seconds on a clean copy of the bases. Also fails when a file in `firmware/patches/` is in none of `ORDER`, `MISPLACED` or `PARKED` (4 parked: UX30, UX31, UX34, L05; 551 + 4 = 555 files) | none (tooling) | `scripts/fw-patch-check.py:22-43`, `firmware/patches/PARKED` | shipped | none on the unit. On the computer: `bash scripts/verify.sh fw` runs it first (builds nothing) |
| `MISPLACED` (3 rows: 075, 106, 107; all repaired by B01): the replay skips the compile step right after those patches | none (tooling) | `firmware/patches/MISPLACED`, `scripts/fw-rebuild.sh:63` | shipped | none on the unit. On the computer: `bash scripts/fw-rebuild.sh --list-misplaced` |
| Build kinds: 19 in the `case`. Each kind is a list of overlay files after `sdkconfig.defaults`. Shipped kind is `nofont` (asset store on, stock text font left out). `lean` also drops the stock apps' pictures. `bench` adds serial tools, face bench and the memory line. `*bench` kinds add the bench and gate files to their base. `devcapture` and `devdebug` are dev images, marked `DEV-KEY-BUILD`, and `scripts/release.sh` refuses them | none (tooling) | `scripts/fw-build.sh:17-38`, `firmware/configs/sdkconfig.<kind>.defaults` (16 files), `sdkconfig.core.defaults` (log level WARN, IPv6 off; added by S01 and S02 to every kind) | shipped | `self.version.get` field `image_kind` (`core`, `nofont` or `lean`; `nofontbench` and `devcapture` also report `nofont`) |
| Required patch header lines: `# Intent:` and `# Placement: unit \| host \| home-preset (reason)` on every patch (555 of 555); `# Upstream:` names the edited upstream files (526); `# Check after a flash:` (504) and `# Memory cost:` (86) are convention. Only `# Placement:` is enforced by a script | none (tooling) | `scripts/boundary-check.sh:24-26`, `docs/design/CODEMAP.md` | shipped | none on the unit. On the computer: `bash scripts/boundary-check.sh` (prints `boundary: ok`) |
| Two patch folders. New patches go to `firmware/patches/` with a row in `ORDER`. The old numbered folder (130 files) feeds only `recipe.sh` and `scripts/patch-replay.sh` and gets no new patch | none (tooling) | `host/maipai_body/bodies/stackchan/firmware/patches/`, `host/maipai_body/bodies/stackchan/firmware/recipe.sh` | shipped | none on the unit. On the computer: `ls host/maipai_body/bodies/stackchan/firmware/patches \| wc -l` (130) |
| Build number `fw_build`: a release passes `--build-number N` to `scripts/release.sh`. A dev build gets the next free number above every signed folder and the lab host's last build, never below 10001. `fw-build.sh` writes `CONFIG_MAIPAI_FW_BUILD` only when `FW_BUILD` is set. 10000 + 10*SF + n: 12524 is family SF252, try 4. The unit reports the higher of that number and the confirmed number in flash | none (tooling) | `scripts/fw-ship-dev.sh:54-58`, `scripts/fw-build.sh:56`, `fw:main/Kconfig.projbuild:266`, `fw:main/hal/maipai_version.cc:94` | shipped | `self.version.get` field `fw_build` (12524 on the bench robot) |
| Image guards: over 4,141,876 bytes is refused (80 percent of the 5,177,344 byte update slot); a shipped kind with under 64 KB left is refused; the eFuse check and the key scan run on every build | none (tooling) | `scripts/fw-build.sh:84-94`, `scripts/efuse-check.py`, `scripts/check-no-keys.py`, patch 156 | shipped | none on the unit: a build-time `SIZE:` line. `self.version.get` field `image` says whether the image is signed or cable flashed |

## Known gaps

- `docs/design/firmware-rebuild.md` says the default build is the plain image and the rebuild applied 238 of 238 patches. The code default is `nofont` and `ORDER` holds 551 rows (`scripts/fw-rebuild.sh:14`).
- The usage line in `scripts/fw-build.sh:2` leaves out `devcapture`, `devdebug` and `scantest`; the one in `scripts/fw-rebuild.sh:4` says `--kind plain|bench|gate` and leaves out the `nofont` default.
- `scripts/fw-rebuild.sh:63` skips the compile only after a patch that is itself in `MISPLACED`, not after the patches between it and B01. Nothing records whether those in-between trees compile.
- `self.version.get` `image_kind` cannot tell `nofont` from `nofontbench` or a dev image (`fw:main/hal/maipai_image_kind_core.h`).
- `sdkconfig.devcapture.defaults` exists only after patch SF177 is applied, so `firmware/configs/` is not the full list of overlays.

## Unproven

- UNPROVEN: the final tree `n1125g` was built from the current `firmware/patches/ORDER` of `main`. Deciding check: compare the `elf` field of `self.version.get` with the first 9 hex characters of the ELF SHA-256 in `~/stackchan-builds/<elf>/`.
- UNPROVEN: the bench robot image of 2026-11-25 is kind `nofont`, not `nofontbench` or `devcapture`. Deciding check: through the lab host route `dev/tool` with name `tools/list` (read-only), look for `self.bench.heap_info`; it is registered under `CONFIG_MAIPAI_SERIAL_TOOLS` (`fw:main/hal/maipai_bench.cc:11`). Its absence rules out `nofontbench` but not `devcapture`, so also match the `elf` field to the saved build.

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.version.get`: `fw_build`, `version`, `image_kind`, `built`, `elf`

## From the code

Everything below is read from the code on each run.

Unit tools (0): none.

Build switches its patches add (2): `CONFIG_MAIPAI_PARTITION_EXTRA_ASSETS`, `CONFIG_MAIPAI_PARTITION_TEXT_FONT`.

Build kinds (17, one `firmware/configs/sdkconfig.<kind>.defaults` each): `aec`, `avatar`, `bench`, `cam640`, `cloudtest`, `cloudtest.late`, `devdebug`, `full`, `gate`, `heaptrace`, `idlestream`, `irnfc`, `lean`, `linkpsk`, `nofont`, `scantest`, `talkover`.

Firmware files its patches touch (23; the number is how many patches): `firmware/main/CMakeLists.txt` (7), `firmware/main/Kconfig.projbuild` (2), `firmware/main/hal/board/stackchan_display.cc` (2), `firmware/sdkconfig.core.defaults` (2), `firmware/CMakeLists.txt` (1), `firmware/main/apps/apps.h` (1), `firmware/main/hal/hal_imu.cpp` (1), `firmware/main/hal/hal_ws_avatar.cpp` (1), `firmware/main/hal/maipai_bt_disabled.cpp` (1), `firmware/main/hal/utils/motion_detector/motion_detector.h` (1), `firmware/partitions.csv` (1), `firmware/sdkconfig.defaults` (1), `firmware/xiaozhi-esp32/main/application.cc` (1), `firmware/xiaozhi-esp32/main/application.h` (1), `firmware/xiaozhi-esp32/main/boards/common/esp_video.cc` (1), `firmware/xiaozhi-esp32/main/boards/common/esp_video.h` (1), `firmware/xiaozhi-esp32/main/boards/common/i2c_device.cc` (1), `firmware/xiaozhi-esp32/main/boards/common/i2c_device.h` (1), `firmware/xiaozhi-esp32/main/boards/common/wifi_board.h` (1), `firmware/xiaozhi-esp32/main/boards/m5stack/core-s3/cores3_audio_codec.cc` (1) and 3 more.

## Patches

11 of 650 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `A02` | A02-grow-assets-partition | partitions.csv |
| patch `C06` | C06-interface-repair | stackchan_display.cc, hal_imu.cpp, motion_detector.h |
| patch `098` | 098-bluetooth-off | CMakeLists.txt, maipai_bt_disabled.cpp, sdkconfig.defaults |
| patch `096` | 096-drop-cjk-font-and-emoji | CMakeLists.txt, stackchan_display.cc |
| patch `099` | 099-wifi-only-and-fewer-sounds | CMakeLists.txt |
| patch `099` | 099-no-jpeg-decoder | CMakeLists.txt, hal_ws_avatar.cpp |
| patch `S01` | S01-core-trim | CMakeLists.txt, CMakeLists.txt, apps.h, sdkconfig.core.defaults |
| patch `B01` | B01-xiaozhi-base-adapt | application.cc, application.h, esp_video.cc, esp_video.h and 7 more |
| patch `S02` | S02-core-sdkconfig-defaults | sdkconfig.core.defaults |
| patch `SF80` | SF80-option-to-leave-the-stock-text-font-out-of-the-assets | CMakeLists.txt, Kconfig.projbuild |
| patch `SF85` | SF85-option-to-leave-the-stock-pictures-out-of-the-assets | CMakeLists.txt, Kconfig.projbuild |

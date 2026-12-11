# Install is setup: one wizard, then a robot that boots fully set up

Owner plan, 2026-11-20 (replaces the first draft of 2026-11-19). The first real first-run attempt showed three problems: the hotspot opened no setup page, typing an address by hand is not acceptable, and installing the software was a separate chore from setting the robot up. So the install and the setup are one guided wizard that runs BEFORE the flash, collects everything, then writes a robot that boots already configured. Everything stays changeable later in the dashboard.

## What the owner sees (the Add a robot wizard, new order)

Step 0 asks "Does your robot have the software?" with three big, equal choices. Route 1 carries a "Recommended" tag because the computer, not the browser, writes the robot, so it works in every browser.

1. **Plug the robot into this computer** (the setup wizard below).
2. **Plug it into another computer** (web installer page, Chrome or Edge).
3. **It already has the software** (the hotspot path with QR codes and the six digits).

Route 1 steps, one question or one action each, every step skippable only where it says so:

1. **Choose your robot.** One step with a live preview. Pick a character (atlas, bruno and the other characters, each shown as its kit face), then the name, which starts as the character's own name and follows the character until the person types or suggests one. A character sets its kit face, voice, persona and language in one tap (the existing Characters data). Host-side parts (persona, voice, language, brain-related settings) are stored on the host. The character's kit face is installed over the paired link right after the robot connects (the post-flash step that already exists). The wizard is one wide card (about 1000 px at most) over the blurred, dimmed dashboard; at a normal laptop size step 1 fits without an inner scroll.
2. **Home Wi-Fi.** Name, password with a Show toggle, "It stays on this computer. It is only written to the robot." An optional second network.
3. **Choose your AI.** Always asked, never defaulted: MaiPai Home, your own model, hosted, or set one up on this computer (four bundle tiers shown, the person presses Download; `docs/design/local-ai-setup.md`). The host address is filled from this computer (`host_address.py`), shown as a read-only line, never typed.
4. **Away from home with Tailscale (optional).** A navy "Tailscale · optional" badge above the title, then one plain line with Tailscale in bold ("Tailscale lets your robot reach this computer when you are away. Skip it if you only use the robot at home."), the key field, then the picker of this person's Tailscale computers by name (this computer first, chosen), "Enter a name instead" for a typed name, and "How to get a Tailscale key" as a clear link button. Skip is always there. The review shows the row as "Tailscale: <computer name>" and merges name, character and color into one "Robot" row.
5. **Review.** One summary card with an Edit link per line. The password shows as dots, the Tailscale key as "A key is set".
6. **Install.** Plug in, pick the port (auto-detected), the signed image is verified, then a progress bar with stage names and plain errors.
7. **Hello.** The robot boots, joins Wi-Fi, appears in the dashboard already paired, and says hello with its new face. No six digits, no hotspot.

Routes 2 and 3 keep the digits and the hotspot, as designed before.

## Pre-pairing (why no six digits)

The USB cable is physical proof the person holds the robot. So the installer pairs it itself (built, `prepair2`):

1. Before writing, esptool reads the chip MAC (the robot's device id, lower case).
2. The host makes the pairing key K (`secrets.token_bytes(32)`) and a pairing token, and puts both into the provisioning record (`pairkey`, `token`).
3. Only after the flash succeeded the host stores the SAME K and the token's digest under the robot's id in one pairing record (`PairingStore.adopt_prepaired`; the link stays plain until the encrypted link is switched on). The robot makes its own Client-Id, so the record binds it on the first connection that presents the right token. A failed or canceled flash stores nothing, so a retry makes a fresh K.
4. The job waits for the robot to connect (about two minutes), installs the character's kit face over the paired link, calls the robot tool `self.adoption.finish`, and ends at the stage `Hello`. If the robot never connects the wizard says so ("The robot did not connect. Check the Wi-Fi name and password, then try again") and the pairing and record of this attempt are removed. If `finish` fails the job says "The robot did not finish setting up. Press Try again." and keeps the install.
5. LEGACY: a robot on firmware that predates the record's `pairkey` (the `old_firmware` job option, or `"record_pairkey": false` in the release's `unit-version.json`) gets the old record and the 15 minute pre-approval (`PairingStore.expect_device`) instead, with no K and no finish step.

The Tailscale key goes straight into the NVS image (never over the air). The robot erases it after it joins, as the Away design says. The kit face for the chosen character is written into the store (assets) partition image at flash time.

## Secrets and files (hard rules)

- The signed image: manifest signature against `flasher/trusted-keys.json` and every file's SHA-256 are verified before the first byte is written. A bad image stops with "This software file does not match its signature. Nothing was written to your robot." No override here.
- Every file that holds a secret (the NVS image with Wi-Fi password, K, token and Tailscale key, and any CSV made on the way) lives in a private temp dir (mode 700) as mode 600 files, and is deleted in a `finally` right after the flash, on success, failure and cancel. Never logged, never in an error text, never in the repo or a release, never in browser storage.
- The API never echoes a password, K, a token or a key. The job object holds none of them after the images are built.
- The host address in the image is the host's own LAN address and port, never typed.
- esptool is GPL-2.0-or-later: an OPTIONAL pip extra (`flash`) installed from the package index, never vendored, with a `THIRD-PARTY.md` row. When it is missing the step shows one fix button that installs it after a plain confirmation.

## Failure and resume

- The wizard state (choices, not secrets) survives closing the wizard, like the other wizards. The Wi-Fi password and Tailscale key are kept only in the page's memory for this wizard, so closing the tab asks for them again.
- Errors in plain words, each with a fix: no port found (cable, a cable that only charges, driver), port busy, permission denied, bootloader button needed (picture), cable unplugged during the write (safe to retry), write or verify failed, signature or hash mismatch (nothing written).
- One install job at a time. Cancel works between stages.
- A flash that fails after the erase leaves the robot without software; the wizard says so and keeps the retry button. The USB recovery path in `docs/design/release-and-updates.md` stays valid.

## Host API (`/api/stackchan/install/`, dashboard session only, never reachable by the robot)

| Call | Does |
| --- | --- |
| `GET ports` | `{ports:[{path, description, vid, pid, likely_robot}]}` |
| `GET release` | `{version, ok, error?}`: verify result of the release the host would flash |
| `POST flash {port, ssid, password, ssid2?, password2?, name, character, lang, tailscale_key?}` | starts a job, returns `{job}` |
| `GET flash/<job>` | `{stage, percent, done, error?:{message, fix}, device_id?}` polled each second |
| `POST flash/<job>/cancel` | stops between stages |

Host-side settings from the character, brain and language are saved through the existing settings and brain APIs when the job succeeds, not inside the job.

## Route 2 and Route 3 (unchanged in intent)

Route 2: the host serves `/install` with ESP Web Tools and a manifest generated from the verified release, the host address as a QR code for the other computer's phone, one plain line "This works in Chrome and Edge. Safari and Firefox cannot write to a robot over USB.", and Improv Wi-Fi over serial for the Wi-Fi. ESP Web Tools is vendored with its license, never loaded from a CDN. Route 3: the robot screen shows a Wi-Fi join QR, the dashboard shows a QR of the robot's setup page address, firmware adds a captive portal, the typed address stays under "Type it instead", then the six digits.

## USB first (owner refinement, 2026-11-20)

The primary action is USB, not "Add a robot". The empty welcome has one big card, "Connect a robot with USB" (a USB-C cable picture; subtitle "to add a new robot or rebuild one"). The top bar button says "Connect with USB". A quiet link, "No cable? Other ways", opens route 2 (web installer for another computer) and route 3 (hotspot with QR). The nav lock tooltip and toast say "Connect your first robot first".

The card opens "Plug your robot into this computer": a live screen. The host watches the serial ports (the page polls `GET install/watch` every second) and reacts on its own:

| What appears | The screen says | Then |
| --- | --- | --- |
| Nothing | "Plug your robot into this computer with a USB-C cable." | keeps watching; after 20 s shows the cable picture and the "cable that only charges" hint |
| A StackChan, chip id unknown to the host | "Found a new robot." | the setup wizard (seven steps, one more when the AI is not set) starts |
| A StackChan the host has a record for (chip id or MAC) | "Found <name>." | two big choices: **Rebuild** (reinstall the current signed software and write the saved settings again: name, character, brain, away, pairing; for a broken, blank or old robot) and **Set up again from scratch** (the wizard with empty fields; erases the old pairing after a confirm) |
| A USB device that is not a StackChan | "This is not a StackChan." (one plain line, the device description) | keeps watching |
| A StackChan in bootloader mode (ROM ids) | "Your robot is waiting for software. That is fine." | the same flow as a new robot, nothing else to do |
| A robot that answers but cannot be read | the reset-button sentence below, with the picture | keeps watching |

Watch API: `GET /api/stackchan/install/watch` returns `{state: none|new|known|other|bootloader|unreadable, port?, description?, chip_id?, robot?:{device_id, name}}`. Reading the chip id costs one esptool `chip-id` call, made once per newly appeared port, never in a tight loop. Unplugging mid-flash: the job ends with "The cable came out during the install. Plug it in and press Try again. Nothing half-installed is used." and the pairing record of that attempt is not written.

Bootloader and blank robots: the one sentence is "If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again." **Verify with a photo of the real robot** (the owner confirms it at the first real flash). The robot has no other hardware button. The robot's own "Change Wi-Fi" is a button on the robot's Wi-Fi page, opened from the Wi-Fi tile (swipe up; tile page, not yet seen on the real screen: verify with a bench snapshot), and "Reset" is in the robot's Quick settings (hold 3 seconds on the screen), not a button.

## The watch never touches the port (rule, 2026-11-20)

Opening a serial port makes esptool toggle the reset lines, and `--after no-reset` leaves the chip in ROM download mode (blank screen). So:

- The USB watch (the page polls it every second) never opens the port and never runs esptool. The robot's id is its USB serial number, which is its MAC address, read from the port list.
- esptool runs only inside an install job (and the job's first read of the id), after the person pressed Start. The sheet says "Your robot will restart a few times. That is normal." before that.
- No test opens a real port or runs esptool: `hardware_allowed()` is False under pytest and when `MAIPAI_NO_USB` is set (the test setup sets it), `list_ports()` returns nothing, `probe_port` refuses and the esptool runner raises. `MAIPAI_ALLOW_HARDWARE=1` is the deliberate way. A test counts opens and esptool calls across polls and fresh services and expects zero.

## Per-robot record (needed for Rebuild)

The host keeps `install-records.json` in its data dir (mode 600), one entry per robot id: name, character, language, brain route name, away on or off, Wi-Fi network NAME, host address, software version and the time. It holds no Wi-Fi password and no Tailscale key. Rebuild asks for the Wi-Fi password again unless the owner ticked "Remember my Wi-Fi password on this computer" (default off); when ticked the password is kept in the host's credential store (the same place the settings keep secrets, mode 600), and removed when the box is unticked or the robot is forgotten. The pairing key is the host's own already (the pairing store). "Forget this robot" removes the record.

## What the firmware record carries today

`docs/design/provisioning.md` on fw/faces is the definition: namespace `mp_prov`, `ver` 1, `ssid0..2`, `pass0..2`, `host`, `name` (index 0 to 6), `lang` (en or es), `hub` and `tskey` (both or neither), `done` (set by the robot). The installer writes it with the same rules as `scripts/provision-nvs.py` (that script and the firmware's `maipai_prov_core.h` are the one definition; the host keeps a parity test against the table). First-flash files and offsets come from the release's `flasher_args.json`: bootloader 0x0, partition table 0x8000, ota data 0xd000, app 0x20000, assets 0xA00000, NVS 0x9000 (size 0x4000). The robot's USB: vendor 0x303A, product 0x1001 in app mode; the ROM bootloader ids come from firmware's note.

The record now also carries the pairing key (`pairkey`, 32 bytes), the pairing token (`token`), the brain route (`mode`, 0 Home, 1 own, 2 set up for me, 3 hosted) and `finish` (1 only when the name, language and route are all there; the wizard shows the privacy notice before it starts the job). The host writes exactly firmware's final record; `host/tests/test_install_watch.py` runs firmware's `scripts/make-provisioning-image.py` (read from git) on the same spec and compares the rows and the image bytes. The kit face itself is not in the record: the host installs it over the paired link after the robot connects. Details: `docs/dev/install-flash.md`.

## Updated slices

| Slice | Files | Worker |
| --- | --- | --- |
| A, core (ports, verify, NVS record, esptool job, API) | `install_flash.py`, route block | landed |
| A2, watch, chip id, pre-approval, per-robot record, Rebuild and From scratch jobs | `install_flash.py`, `install_records.py`, route block | landed (`prepair`) |
| A3, final record, true pre-pairing, post-flash steps (face, `self.adoption.finish`, `Hello`) | `install_flash.py`, `xiaozhi/pairing.py`, route block | built, uncommitted (`prepair2`) |
| B, UI: welcome USB card, watch screen, wizard steps, review, Rebuild and From scratch screens, renames | `settings_ui_p_install.py`, `settings_ui_p_addrobot.py`, `settings_ui_p_home.py`, `settings_ui_shell.py`, i18n | `installui` |
| C, route 2 page | `install_page.py`, `flasher/` | landed |
| D, QR | `qr.py`, `settings_ui_p_qr.py` | landed |

## QR component

`maipai_bot_host/qr.py`: `svg(text, *, label, scale, dark, light)` with segno (BSD-3-Clause, already a dependency), error correction M, quiet zone 4, inline SVG with `role="img"` and an `aria-label`, no network. A dashboard helper `qrEl(text, label)` fetches `GET /api/stackchan/qr` (same origin, text up to 256 characters).

## Slices

| Slice | Files | State |
| --- | --- | --- |
| A, core: ports, verify, pre-pair, NVS and store images, flash job, API | `install_flash.py`, route block in `settings_page.py` | worker `installcore` |
| B, wizard UI (steps 0 to 8) | `settings_ui_p_addrobot.py`, `settings_ui_p_install.py` | after the brain wizard lands |
| C, route 2 page | `install_page.py`, `flasher/` | worker `qr` |
| D, QR | `qr.py`, `settings_ui_p_qr.py` | worker `qr` |

## Tests

- Fake serial device and fake esptool (call order, progress, failure at each stage, cancel, MAC read).
- Verify first: a changed byte, an unknown key and an unsigned manifest each refuse and the fake esptool is never called.
- Pre-pair: the record exists only after success, a failed flash leaves none, K and the token in the NVS image match the store (decode the image), a two-robot host keeps both records apart.
- Secrets: none of password, K, token or Tailscale key appears in a log line, response, exception text, job state or any file left after the job; the temp dir is gone after success, failure and cancel; image files were mode 600.
- Wizard UI: every step renders, review shows dots not secrets, the three routes are equal, skip rules, no six digits after route 1, look at each step in the browser pane.
- Real hardware: one real flash by a person (`NEEDS-PERSON.md`).

## Open items, waiting on firmware

The provisioning record fields and sizes (Wi-Fi, host address, name, language, K, token, Tailscale key, character selection, brain route, style recipe asset name), the store partition layout for the recipe asset, the MAC and device id format, USB ids, flash offsets, the bootloader button instructions, Improv support, boot announce. Slice A keeps them in one table at the top of `install_flash.py`, filled from firmware's `docs/design/provisioning.md`.

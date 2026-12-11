# Firmware memory

Internal RAM is the constraint. Flash and PSRAM are comfortable. Figures below were measured or estimated on the
old base and must be re-measured on the new base (firmware-base.md) before any saving is trusted.

## Known numbers (old base)

- PSRAM: about 7.2 MB free of 8 MB.
- App slot: 5 MB, about 1.75 MB free (34 percent). Assets partition: 3.7 MB free.
- Static internal RAM: 173,247 B used of 341,760 B. 168,513 B left for heap.
- Free internal heap: about 76 KB (low water 53 KB) before the private-network client. About 29.7 KB (largest block 28.7 KB) with it on.
  The gap of about 23 KB matches that client's estimated 20 KB.
- Thin stacks: audio input 1.76 KB, audio output 1.58 KB, reconnect 2.1 KB, avatar 1.43 KB, detection 1.85 KB.
- Headroom was only 4 to 5 KB above the floor with the client on. Nothing new fits in internal RAM without freeing something first.

## Memory gate (every build step)

1. Flash the unit. Run one full spoken turn with camera and music on. Read the per-minute memory report for 10 minutes.
2. Pass: steady `internal_free` at least 25 KB, lowest seen at least 15 KB, `int_big` at least 16 KB.
   No reset, stall dump or watchdog fire. Audio lateness p95 no worse than baseline.
3. A step costing more than 4 KB steady needs a written reason. More than 8 KB means move a stack or buffer to PSRAM first.
4. New features allocate from PSRAM. A new internal stack needs a measured high-water mark with at least 1.5 KB left.
5. Flash: keep at least 20 percent of each OTA slot free. PSRAM: keep `psram_min` above 6 MB.
6. The stop-word model needs at least 34 KB free at creation.
7. Record every number in a table with build id and date.
8. A latency gate sits beside it: p95 per stage must not get worse.

## Freeing internal RAM first (estimates, order of work)

1. Start the private-network client only when the LAN path fails: about 20 KB, plus about 220 wakeups a second. Needs a clean stop.
2. Close the PSRAM-stack experiment (Opus stack to PSRAM): up to 24 KB, needs a 30 minute soak.
3. Wi-Fi and lwIP IRAM options off: 10 to 25 KB static, throughput risk.
4. Find the 36 KB static `.bss` and 36 KB `.data` consumers: 5 to 30 KB.
5. Wake engine alloc-more-PSRAM: 5 to 20 KB.
6. Small-allocation threshold 512 to 256: 3 to 8 KB.
7. Wi-Fi buffer counts, AMPDU, LVGL draw buffer, camera DMA buffer, avatar task stack: a few KB each.
8. Remove the gateway fallback, MQTT and IPv6 (small RAM, 25 to 40 KB flash).

Change one variable at a time. None of these is proven until measured.

## Cut list (flash, ranked, estimates)

1. Old stop-word model out of assets: about 2,136 KB. Replaced by a small command set (decision 15).
2. Icon font subsets: 70 to 80 KB. 3. ASCII-only font: about 100 KB (accented names would show blank).
4. MQTT out of the source: about 25 KB. 5. Cert bundle reduced to the roots we need: 35 to 65 KB.
6. Wi-Fi portal page replaced: 65 to 75 KB. 7. Unused LVGL widgets: 15 to 30 KB. 8. IPv6 off: 10 to 20 KB.
9. Log level to WARN: 30 to 80 KB. 10. Wi-Fi extras off: 20 to 60 KB. 11. Leftover stock sounds: about 15 KB.

Do not: turn C++ exceptions off (tool exceptions are caught so a failed tool never fails the answer), move scheduler functions to flash, drop the logging library.

## Size floor (2026-11-24)

`scripts/fw-build.sh` prints a `SIZE:` line for every shipped kind and refuses a shipped kind (nofont, lean, plain) when under 64 KB are left (development kinds such as devdebug print the line only; the debug image of 2026-11-24 left 47 KB) below the over-the-air limit (4,141,876 B; `MAIPAI_FW_SIZE_FLOOR` overrides the floor in bytes). On 2026-11-24 the nofont image left 86,724 B.
Room that can be freed without touching a feature, from the cut list above, in order of size per effort: log level to WARN (30 to 80 KB), the cert bundle reduced to the roots we need (35 to 65 KB), Wi-Fi extras off (20 to 60 KB), unused LVGL widgets (15 to 30 KB), IPv6 off (10 to 20 KB), MQTT out of the source (about 25 KB). Each is an estimate until a build measures it.

## Reading the diag memory check on a debug image (2026-11-24)

A devdebug image runs comprehensive heap poisoning, which adds a guard to every block, so its `mem.internal` largest free block reads lower than the shipped image (21,492 B on build 12520, against the 24 KB warn line). A warn there is expected, not a regression. `self.diag.run` now says which kind runs: the `ota.image` line ends with "debug image: heap poisoning on, internal memory reads lower" or "release image" (patch DG03, from `CONFIG_HEAP_POISONING_COMPREHENSIVE`). Judge the 24 KB line only on a release image: on the next nofont flash `mem.internal` must read ok, and the `ota.image` line must say "release image".

## Tiers

- Tier 0, resident core: audio loop and one wake model, face and ring, network and pairing, clock and timers, settings, local commands, privacy cues.
- Tier 1, local modules the owner installs (work offline): face packs, one language pack, sound packs, a chosen number of game packs, alert tones.
- Tier 2, host-run (online only): other games, vision, tutors, rare-script caption rendering. Offline they hide with a plain message.
- Tier 3, hub-only: household features.

Every optional module has a manifest: `needs_host`, `offline_ok`, `flash_kb`, `psram_kb`, `internal_kb`, `max_runtime`.
The settings page shows a budget meter. A module that does not fit is refused in plain words, naming what to remove.
Games and packs are signed data run by one engine. No scripting runtime.

## Rule: off costs no memory

1. Build switch: a Kconfig flag and a `firmware.toml` option compile the feature out.
2. Runtime switch: linked but off means no task, no heap or PSRAM, no timer, no socket, nothing in the idle loop.
3. Proof: the gate runs one baseline with the feature compiled out and one with it linked but off.
   `internal_free` and `int_big` must match within about 1 KB.
Linked code can still hold static internal `.bss` and `.data`. For each optional feature read the linker map first and move large buffers to PSRAM.

## Guardrails for dynamic memory

1. Heavy choices (client, camera stack, wake model, language, face pack, games) are made in settings and apply at next restart.
2. The core reserves its pools first, in a fixed order, and keeps them.
3. Module data lives in PSRAM only. One PSRAM arena (for example 256 KB) with a bump allocator reset on exit.
4. Small packs are read in place from flash by memory mapping.
5. Admission control: a module starts only if the arena and the internal watermark allow. Never try and see.
6. Every module allocation is checked. A failure aborts that module, frees the arena, shows a message. The core keeps running.
7. Modules load only when idle. The audio hot path stays internal.
8. Lazy start is limited to features built for it, with one owner and a leak-tested clean stop.

Tests: cycle every module on and off 1,000 times (return to baseline within about 1 KB), a 24 hour soak, forced allocation failures,
the heaviest allowed combination at once, stall and latency checks with a module loaded.
Stages: (1) v1 selects everything at boot, nothing swaps at run time. (2) The PSRAM arena after v1 data. (3) Hot swap only if the first two prove stable.

## Open

- Re-measure the baseline on the new base and settle the 29.7 versus 76 KB figures with two 10 minute runs from one build id.
- Whether the new base leaves enough room that stages 2 and 3 are unnecessary.
- Which task stacks the minute report omits.

## Dance ladder and movement limiter (patches ML01, MD01 to MD03), 2026-11-17

Gate image soak, 12 minutes, unit on the USB cable (first build, before the stale-reading fix, which changes no allocation):
`internal_free` median 85939 (floor 40000), `internal_min` 33484 (floor 24000), `int_big` 38912 (floor 24000), `psram_min` 7170496
(floor 6000000), no panic, no watchdog fire, no host drop; lowest margins on our tasks 1176 (tcp_receive) and 1444 (Svc).
App image grew by about 13 KB of flash (3598000 to 3611360 bytes, plain). New steady RAM: one small struct for the limiter (about
80 bytes) and, while a dance runs, one modifier (about 450 bytes) on the heap; no new task, no new stack. `scripts/psram-stack-lint.py`
reports 0 unreviewed paths.

## Image diet (patches DT01 and DT02, 2026-11-25)

Build 12529 (nofont, main f564b7d1) left 66 KB under the over-the-air limit (floor 64 KB) and a largest free internal block of 25,600 B (line 24,576 B). Features queued for the face, the camera icon and the listen window need real room first. The cuts below change no shipped behavior and leave the echo canceller, the wake word, the touch fix DS04 and the icons alone. Measured on replay folder n1125m (all 555 patches), kind nofont, same toolchain.

| Measure | Before (12529) | After | Change |
|---|---|---|---|
| App image (`SIZE:` line) | 4,074,064 B | 3,773,776 B | -300,288 B |
| Room under the 4,141,876 B limit | 67,812 B (66 KB) | 368,100 B (359 KB) | +300,288 B |
| Static internal RAM (DIRAM) | 174,435 B | 167,403 B | -7,032 B |
| `_heap_start` (start of the internal heap) | 0x3fcb3b60 | 0x3fcb0ee0 | 11,648 B more heap |

Where the bytes went (per archive, from the linker map; image bytes): `libmain` 1,135,094 (our code, 749,760 of it code), `lvgl` 339,332 (fonts 85 KB, `lodepng` 25 KB), `libesp_stdio` 297,346 (this is the merged string table of the whole image, 296 KB), the stock text fonts 248,167, esp-dl wake model code 189,359, `libstdc++` 185,146, Opus and codec 171,215, Wi-Fi 161,454 plus 70,679, mbedTLS 120,123. The 16 phrase clips total 74,745 B (the whole embedded sound set is about 130 KB); each clip is already below 8 KB, so they are not worth a re-encode. Internal RAM: the linker map shows no large static buffer (largest are the esp-dl sigmoid table 5,680 B, the FreeRTOS interrupt stack 4,192 B and the Wi-Fi connection table 4,104 B). The measured stack margins in the lab log (2,134 marks) already sit at or under the 1.5 KB rule for `audio_input` (1,348 B lowest) and `main` (604 B lowest), so no task stack is cut.

What was cut:

| Cut | Where | Saved | Behavior |
|---|---|---|---|
| C++ stream and locale classes out (two `stringstream` uses split by hand; fmt fixed thousands separator; ArduinoJson without `std::ostream`) | patch DT01 | about 172 KB of `libstdc++` and 19 KB of `libc` | same wake words, same avatar word match; no `{:L}` formatting exists in the tree |
| Assert text out of the shipped image (`COMPILER_OPTIMIZATION_ASSERTIONS_SILENT`) | `sdkconfig.nofont.defaults` | about 38 KB of strings and some code | an assert still aborts; the core dump still names the place |
| Unused LVGL widgets off (calendar, roller, table, text area, drop-down, spinner, scale, button matrix, check box, switch, arc label, image button, label text selection) | `sdkconfig.nofont.defaults` | about 33 KB | none of them is created by any screen (source search) |
| Log functions out of IRAM (`LOG_IN_IRAM` off) | `sdkconfig.nofont.defaults` | most of the 7,032 B of internal RAM (the three config cuts together measure 7,032 B) | logging from code that runs with the flash cache off is no longer safe; none exists in our tree |

Kept on purpose: `CONFIG_MBEDTLS_ERROR_STRINGS` (the private-network client calls `mbedtls_strerror`; turning it off fails the link), `ESP_ERR_TO_NAME_LOOKUP` (Wi-Fi and network diagnostics print the error name), `lodepng` and the four Montserrat sizes (a source search finds uses), C++ exceptions, the Opus encoder and decoder, the JPEG encoder (photo describe), the vendor flash drivers (an unknown flash chip on a unit), Wi-Fi WPA3.

Not proven here: the largest free internal block on the robot. The heap now starts 11,648 B earlier, which can only enlarge the main free region, but the block size depends on what is allocated after boot. After the next flash, read `heap_mark` (`int_big`) on a shipped-kind image and the 10 minute memory gate; the target is 28,000 B or more. The Wi-Fi IRAM options were already off, so there is nothing more to take there without a throughput test.

## Avatar tasks (patches SF44b and SF44c, 2026-11-25)

SF44b starts the avatar service at every boot, which creates the `avatar_remote` task, and the host socket adds an `avatar_rx` task while it is connected. On internal stacks that is 8,192 plus 4,096 bytes, about 12 KB, against a largest free internal block of 34,816 bytes on build 12530 (line 24,576 bytes).

SF44c puts both stacks in PSRAM (`xTaskCreatePinnedToCoreWithCaps`, core 1, priority 1, below the touch strip task at 10 and away from `audio_input` on core 0). Only the task control blocks stay internal. A PSRAM stack must not reach flash or saved settings, so the saved voice address, token and link mode are copied by the update task every 5 seconds and the avatar task reads the copy; the host's device-name messages are ignored in this build.

| Item | Before SF44c | After SF44c |
|---|---:|---:|
| Internal stacks | 12,288 B | 0 B |
| Task control blocks, service object, settings copy (estimate) | 1,500 B | 1,500 B |
| PSRAM stacks | 0 B | 12,288 B |
| Expected change of the largest free internal block | about -12 KB | about -1.5 KB |
| App image (nofont, measured on replay) | 3,810,320 B | 3,810,528 B (+208 B) |

The internal figures are estimates from the allocation sizes; nothing was measured on a unit. Deciding check after the flash: the largest free internal block after boot is within 2 KB of the same image with `CONFIG_MAIPAI_AVATAR_TO_HOST` off, and the unit does not restart in the first hour (a flash call on a PSRAM stack asserts at once). `scripts/psram-stack-lint.py` reports 0 unreviewed paths but does not see lambda tasks in these two files, so the avatar task path was reviewed by hand: no saved settings, no flash.

## HIGH PRIORITY, privacy: the privacy boot never ran (patch PB01, 2026-11-25)

`maipai_privacy_boot()` was called at the end of `Hal::startXiaozhi`, after `start_xiaozhi_app()`, whose run loop never returns. It has not run on any unit since patch 106. The saved mute, vision-off and full-quiet bits are read lazily by every gate, so listening, the camera and sound stayed blocked in software after a restart, but the microphone chip was never powered down and read back (`mic_off_verified` stayed 0). PB01 calls it once from the update task at the first standby. Rule for every start-up step: nothing goes after `start_xiaozhi_app()`; use the update task and `maipai_boot_once_core.h`. Deciding check after the flash: mute the unit, restart it, and `self.privacy.get` answers `muted 1` and `mic_off_verified 1`.

Scan of every call that never returns (2026-11-25, final replayed tree). `main()` ends with `Hal::startXiaozhi()`, which ends with `hal_bridge::start_xiaozhi_app()`, which ends with `Application::Run()`, a loop that never returns; nothing follows any of the three. The only statements that ever sat after it were `maipai_privacy_boot()` (never ran since patch 106, fixed by PB01) and `maipai_avatar_start()` (SF44b, never ran, fixed by SF44d). No Mooncake loop runs in this build, so code that registers a Mooncake ability never ticks: its only users are the stripped stock apps (`app_avatar`, `app_dance`, the toast manager, `startBleServer`, which `maipai_bt_disabled.cpp` turns off), so that is harmless. `host/tests/test_firmware_after_app_loop.py` reads the whole patch series and fails when a patch leaves a line after the call in `Hal::startXiaozhi`.

## Build 12531 against 12532, after boot (2026-11-25)

12532 adds the SF249 tall eyes and the light heap poisoning with the stack watchpoint (0c42c438). Both builds ran on USB power with the avatar socket up on 12532. Read with `self.diag.run`. The total free internal heap is not in the diag line; the last boot-time figure on 12532 is the MCP-HEAP line from `self.logs.read` (after all tools: 173,663 B free, 108,160 B lowest, largest block 65,524 B), and no `heap_mark` line was logged after that boot.

| Uptime | 12531 largest free internal block | 12532 largest free internal block | 12532 PSRAM free |
|---|---|---|---|
| 60 s (read at 72 s and 71 s) | 34,816 B | 22,516 B | not read |
| 5 min (read at 327 s and 326 s) | 34,816 B | 22,516 B | 6,403 KB |
| 30 min (read at 1,805 s) | not read | 22,516 B | 6,401 KB |

The block does not move between 71 s and 1,805 s, so the loss of 12,300 B is set at boot, not a leak. The warn line is 24,576 B, so 12532 is 2,060 B under it. App size: 12531 3,821,024 B, 12532 3,833,440 B.

## Build 12533 against 12532 (2026-11-25)

12533 is 12532 with the heap poisoning taken out of the shipped kind (the stack-end watchpoint stays), plus the privacy boot (PB01). Avatar socket up on both. Read with `self.diag.run`.

| Uptime | 12532 largest free internal block | 12533 largest free internal block |
|---|---|---|
| 60 s (read at 71 s and 78 s) | 22,516 B | 25,600 B |
| 5 min (read at 326 s and 318 s) | 22,516 B | 29,696 B |
| 20 min (read at 1,218 s) | not read | 29,696 B |

App size: 12532 3,833,440 B, 12533 3,832,800 B (301 KB under the OTA limit). The block grows from 25,600 B to 29,696 B between 78 s and 318 s, so the early reading is a startup low, not the settled figure. `self.character.status` on 12533 reports `internal_big_min` 29,696 B. 12533 stays at or above the 24,576 B line at every reading.

Follow-up (patch PB02, 2026-11-25, build 12533). After PB01 a restarted unit with nothing muted still read `mic_off_verified 0`. That is by design: with no mute or quiet there is no microphone to power down, so the boot step has nothing to apply, and `mic_off_verified` only means something while the unit is muted or in full quiet. Muting that unit through `self.privacy.set` then showed a second, real defect: `mic_regs` read `47:3f,48:ff,49:ff,4a:ff,4b:ff,4c:ff,06:07`, the chip was powered down, but the read-back demanded 0xff from register 0x47, whose top two bits read 0, so it could never verify. PB02 checks each register against the bits the datasheet defines for it (see the next paragraph; tested) and adds a "privacy boot: ran" warning line. Proof command: `self.privacy.set {mute: 1}`, then `self.privacy.get` must show `muted 1` and `mic_off_verified 1`; `{mute: 0}` returns it to `mic_off_verified 0`. The unit was muted and unmuted once for the measurement and is back to its original state (all zeros).

Datasheet check of PB02 (2026-11-25). Source: Everest Semiconductor ES7210 datasheet, revision 21.0 (24 January 2023), register descriptions 0x47 to 0x4c and 0x06 ([PDF mirror](https://files.waveshare.com/wiki/common/ES7210_DS.pdf)); the esp_codec_dev ES7210 driver (`device/es7210/es7210.c`, `es7210_stop`) writes 0xff to 0x47 to 0x4c, 0x40 = 0xc0, 0x01 = 0x7f and 0x06 = 0x07 for stop, the same sequence `MaipaiMicOff` writes.
- 0x47 (MIC1 LOW POWER) and 0x49 (MIC3): bits 7:6 reserved, bits 5:0 low-power flags (1 = low power).
- 0x48 (MIC2) and 0x4a (MIC4): bits 7:5 reserved, bits 4:0 low-power flags.
- 0x4b (MIC1/2 POWER DOWN) and 0x4c (MIC3/4): all eight bits are power-down bits (reference generator, MICBIAS, PGA 1 and 2 or 3 and 4, ADC modulators, state-machine resets; default 0xff, 1 = powered down). These two registers are the real power-down proof.
- 0x06 (POWER DOWN): bits 7:3 reserved, bit 2 DLL power down, bits 1:0 pull resistors off. 0x01 (CLOCK OFF): bit 7 reserved, bits 6:0 clock gates.
So the low six bits of 0x47 are the meaningful ones and the top two are reserved, which matches the unit's read-back `47:3f`. The earlier PB02 text accepted 0xff for 0x48 to 0x4a; the reserved bits are not part of the proof, so the check now needs exactly the defined bits (0x47, 0x49: 0x3f; 0x48, 0x4a: 0x1f; 0x4b, 0x4c: 0xff) and the read-back that this unit gave (47:3f, 48 to 4c: ff, 06:07, 01:7f, 40:c0) passes every one. The check is no weaker than the datasheet allows on any bit it defines.

Measurement while muted (unit 80:45:6b:4d:35:88, build 12533, lab host, 20:59:21 to 21:00:38 on 2026-11-25): `self.privacy.set {mute: 1}` gave `muted 1, mic_off 1` and, after a second, `mic_regs 47:3f,48:ff,49:ff,4a:ff,4b:ff,4c:ff,06:07,01:7f,40:c0` (registers 0x4b and 0x4c read 0xff: reference, MICBIAS, PGA and ADC all powered down per the datasheet). The shipped image has no microphone level counter (the level tool is bench-only), so the audio path was measured by its wake-word feed instead: the unit's once-a-minute `wake_selftest` reported `fed=150 fetched=47` in every minute before and after the mute window (20:58:38 `fed=149 fetched=48`, 21:00:40 `fed=148 fetched=45`) and `result=skipped why=not_armed fed=0 fetched=0` at 20:59:38 while muted. The host also warned "muted for over 60 s but the unit has not confirmed the microphone chip is powered down", the old wrong check. `{mute: 0}` at 21:00:38 returned the unit to `muted 0, vision_off 0, quiet 0` exactly as found. This shows no samples reach the wake-word engine and the chip's power-down registers read back as defined; it is not a raw measurement of the analog input, which the shipped image cannot give. A bench image with `self.bench.mic3_check` could.

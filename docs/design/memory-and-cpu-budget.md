# Memory and CPU budget: why the unit freezes, and the redesign

Status: design review, 2026-12-02. Steps 1 and 2 are built (SF292, SF293); section 8 has the 2026-12-05 measurements and section 10 the verdicts. Placement: unit firmware (kernel), a robot-neutral budget core, and one profile file per board.

Face latency prep (2026-12-04): SF320 adds devgap-only phase counters for each 10 ms microphone block (I2S read, AFE feed, Opus encode/send, and remainder) plus first reply audio prebuffer time. It is standalone against the current patch tree; SF310 is superseded because its AFE hunk predates WM02. The counters do not change AEC settings or audio scheduling. T0 through T4 build evidence is recorded in `.runs/face-prep.result.md`; no robot was flashed.

AEC filter length (2026-12-05): the echo filter stays at length 4. Length 2 halves the AFE feed cost (8.4 to 4.2 ms per 10 ms block, core 0 idle 9 to 14 percent to 50 percent) and lowers the idle face gap median from 119 to 78 ms, but the echo test fails: with the unit playing its own clip, suppression falls from a median 17.3 dB (microphone rms 8013 to output 2932) to 0.8 dB (8435 to 7387), so the unit would hear itself. The 0.5 s face hitches seen in earlier recordings come from the screen recorder (with it off the microphone task never stalls more than 50 ms), not from the firmware.

The unit runs out of internal RAM because every small screen object is allocated there with no cap, and nothing checks the free amount before a screen is built. Opening the Games page takes the free internal RAM to 56 bytes; the Wi-Fi task then fails to allocate a 50 byte timer and the unit reboots. The reply stutter is a separate fault in task priorities and is not yet measured. The first step is one build option and one small file: give the screen library its own allocator in PSRAM.

How to read the marks: **[M]** measured on the unit (log named), **[R]** read in the code or the build config, **[D]** arithmetic on M and R numbers, **[E]** estimate that a named measurement must replace.

Sources read: the patched tree `~/esp/stackchan-rebuild/gap6/firmware` (dev build 12655, kind devgap), its `build-devgap/config/sdkconfig.h`, the ELF and map, the system library source under `~/esp/esp-idf-6.1.1`, and the logs in `.runs/` (`pagemem1.log`, `gamemem1.log`, `noface-serial.log`, `ring.txt`, `HANDOFF-clock-freeze.md`) plus `gap-trace.result.md` from the earlier stutter rounds.

## 1. The budget today

### 1.1 Internal RAM

The chip has one 425,984 byte region shared by code that must run from RAM and by data (`0x3FC88000` to `0x3FCF0000`) [R, ELF addresses].

| Owner | Bytes | Mark | Source |
|---|---:|---|---|
| Code that runs from RAM, and vectors | 88,320 | R | ELF `.dram0.dummy` |
| Static data (`.data` 30,148 + `.bss` 51,688) | 81,836 | R | ELF. Largest: our code 28,872; Wi-Fi libraries about 16,000; neural tables 5,944; kernel 5,324; audio processor 3,136; core dump 2,824 (map file) |
| Heap at start | about 255,800 | D | region end minus heap start `0x3FCB18B0` |
| Gone by 1.2 s (drivers, display, first tasks) | about 73,400 | D | 255,800 minus 182,415 free in `noface-serial.log` |
| Tool table | 5,720 | M | 182,415 to 176,695 in `noface-serial.log` |
| From tools to idle (audio, wake, Wi-Fi, sockets, private network, face objects) | about 125,000 | M ends, split E | 176,695 down to 46,800 to 53,000 at idle |
| Free at idle | 46,800 to 53,000 | M | `pagemem1.log`, handoff note |
| Largest free block at idle | 25,600 | M | same; it falls from 49,152 to 25,600 while the face frames are composed at boot |
| Lifetime minimum at idle | 33,484 | M | same |

Inside the 125,000 bytes [E unless marked]:

| Owner | Bytes | Mark | Source or how to measure |
|---|---:|---|---|
| Audio service, front end and wake model | about 51,000 | M on an older tree | `docs/design/memory-headroom-2026-11-16.md` (95,163 to 44,163 between 4 s and 6 s). The front end already asks for PSRAM first (`afe_audio_engine.cc:213`) |
| Private network client, running | 20,000 to 47,000 | M on older trees, three readings that disagree | `docs/design/firmware-memory.md:11`, `docs/dev/resource-budget.md`. Measure: `self.bench.heap_info` with the travel switch off, then on |
| Wi-Fi, network stack, sockets | 25,000 to 45,000 | E | remainder. Wi-Fi and the network stack allocate from internal RAM only: `CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP` is not set [R]. Up to 32 send buffers of about 1.6 KB each can exist at a peak (`CONFIG_ESP_WIFI_DYNAMIC_TX_BUFFER_NUM 32`) [R]: about 51 KB worst case [D], more than the idle free amount |
| Standing screen objects (face parts, top row, banner, subtitles) | 5,000 to 15,000 | E | measure: idle free before and after step 1 of the build order |
| Two display draw buffers | 12,800 | R | `main/hal/board/stackchan_display.cc:277` (two of 10 lines, DMA capable) |
| Reserve pool for DMA and internal-only users | 65,536, counted as free | R | `CONFIG_SPIRAM_MALLOC_RESERVE_INTERNAL`. It is not protected from small allocations: see root cause 1 |

Task stacks in internal RAM [R, from the task creation calls and the config; D for the sum]:

| Task | Stack | Task | Stack |
|---|---:|---|---:|
| screen (`taskLVGL`) | 8,192 | camera driver | 4,096 |
| private network key manager | 8,192 | system timer | 3,584 |
| Wi-Fi | 6,656 | `servo_step` | 3,072 |
| `main` | 6,144 | network stack | 3,072 |
| `stackchan` | 5,120 | system events | 3,072 |
| `tailnet` | 5,120 | kernel timer | 2,048 |
| `audio_input` | 4,096 | two idle tasks | 3,072 |
| `audio_output` | 4,096 | two inter-core tasks | 2,560 |
| `ws_reconnect` | 4,096 | private network UDP reader | 4,096 |
| socket reader, one per open socket | 4,096 | **Sum, one socket** | **about 84,500** |

Stacks already in PSRAM [R]: `opus_codec` 24,576, `audio_afe` 12,288, `kit_compose` 8,192, `headtouch` 6,144, `imu` 4,096, `facedet`, `seek` 6,144, `listen_ring` 3,072, `musicfeat` 6,144, and three of the private network tasks. The tasks created inside the speech front end library are not listed: their stacks are not visible in our code.

What a screen costs while it is open:

| Item | Internal bytes | Mark | Source |
|---|---:|---|---|
| Clock page | about 6,000 | M, one reading | `pagemem1.log` (free 46,795 against 52,767 idle; idle itself moves by 5 KB) |
| Games wall, Apps wall | about 10,000, about 6,000 | M, one reading | same |
| Settings | about 10,800 | M, one reading | same |
| Games page (every game in one scrolling list) | 30,000 to 35,000 | E | about 200 objects: up to 15 tiles of 5 objects plus 7.6 card shapes on average (`maipai_pages.cc:666-724`, `maipai_game_cards_core.h`: 24 cards, 182 shapes), at about 120 bytes for a shape and 170 to 300 for a label or holder. No reading exists with this page open: the 15 s heap mark was skipped |
| A running game | 300 to 2,000 | M | `docs/dev/resource-budget.md`; `gamemem1.log` shows no drop of the minimum |
| Face kit resident data | near 0 internal; several MB of PSRAM | R | every large face buffer is allocated in PSRAM (`maipai_kitface.cc`, `maipai_kit.cc`); 39 composed frames hold 149,721 bytes compressed [M]. PSRAM free is 6,458 KB at idle [M, `probe2.log`] |

The budget file `schema/memory-budget.json` lists every page at 2,500 bytes with status `placeholder`, and its baseline says 68,500 free. Both are out of date. The floors it states (median free 40,000, lowest 24,000, largest block 24,000 and 16,000) are the right floors; the unit breaks the lowest floor by a factor of 400.

### 1.2 CPU

Two cores at 240 MHz, tick 100 Hz, so two tasks of equal priority share a core in 10 ms slices [R].

| Core | Task | Priority | Mark | Can hold the core for |
|---|---|---:|---|---|
| 0 | Wi-Fi | 23 | R | short bursts |
| 0 | `audio_input` | 8 | R | short, every 10 ms |
| 0 | private network packet task | 7 | R | per packet |
| 0 | private network relay sender and reader | 5 | R | a secure connection attempt each time the relay is down; `ring.txt` shows `conn=0` |
| 0 | speech front end worker (echo canceller) | 5, library default | not verified | busy for the whole of a reply, because the echo canceller is always on |
| 0 | `tailnet` | 3 | R | short |
| 0 | camera, `facedet`, `seek`, `listen_ring` | 1 | R | a capture took 150 to 600 ms, once 3,379 ms [M, `gap-trace.result.md`] |
| 1 | `headtouch` | 10 | R | short |
| 1 | private network key manager | 7 | R | per handshake |
| 1 | private network control task | 5 | R | parses replies of up to 128 KB |
| 1 | screen (`taskLVGL`) | 4 | R, `stackchan_display.cc:263` | 21 to 110 ms a frame at idle, 300 to 525 ms under load [M]; more than 10 s when an assert spins |
| 1 | `servo_step` | 4 | R | about 9 percent of the core (patch SF268 note) |
| 1 | `stackchan`, `kit_compose` | 3 | R | a face frame takes 130 to 450 ms to compose [M, `noface-serial.log`] |
| any | `opus_codec` | 5 | R | 4 to 11 ms per 60 ms block [M] |
| any | `audio_output` | 4 | R | blocks on the speaker; little CPU |
| any | `audio_afe`, `ws_reconnect`, `hostfind` | 3 | R | |

The task list given to this review said the screen task runs at priority 3. The tree that built 12654 and 12655 has patch SF268 on `ORDER`, so it runs at 4, the same as `audio_output`.

Measured 2026-12-04 with patch SF310 (not on ORDER yet; devgap images print one `AINPUT:` line every 5 s and one `AFE config:` line at start). At idle with the echo canceller on, `afe_iface_->feed` (called from `audio_input`) costs 6.2 to 7.9 ms per 10 ms block on average (up to 74 ms), which is 62 to 76 percent of core 0; the I2S read wait is 18 to 31 percent, the copy and resample work 5 to 7 percent. The config is echo canceller on (mode 5, filter length 4, nlp 2), no noise suppression, no gain control, memory mode 3. Switching the voice detector off, or the wake word off, changed the feed cost by nothing, so the echo canceller is the cost. Halving the filter length (4 to 2) halved the feed cost (2.8 to 3.3 ms per block), took core 0 idle from 9 to 14 percent to 48 percent and cut the screen refresh render time by about a third (idle median gap 105 to 158 ms before, 76 to 102 ms after). The echo path was not measured with the shorter filter, so the filter stays at 4 until an echo and wake test passes.

What the audio path needs so the speaker never runs dry: `opus_codec` must get about 11 ms of CPU in every 60 ms, and `audio_output` must be scheduled within one block. The playback queue holds 2 blocks (6 with the play buffer of patch SF290), so the allowed lateness is about 60 ms (about 360 ms with the buffer) [R, `audio_service.cc`].

What the table shows without any measurement: `audio_output` (4) is not above the screen task (4) or the servo task (4), and it is below six tasks at 5 to 10. `opus_codec` (5) shares its priority with the front end worker and three private network tasks. The audio output path has no priority band of its own.

## 2. Root causes, ranked

### 1. Screen objects drain internal RAM, and nothing stops them (proven mechanism)

- The screen library allocates with plain `malloc` (`CONFIG_LV_USE_CLIB_MALLOC`) [R]. With `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=256`, every allocation of 256 bytes or less goes to internal RAM first (`heap_caps.c:117`) [R]. An object, its style and its property list are each under 256 bytes, so a whole page is built from internal RAM.
- The 64 KB reserve pool is registered with the default capability as its third choice (`esp_psram.c:669`) [R], so small allocations take it too once the main heap is full. Nothing is held back.
- When internal RAM is gone, small allocations spill into PSRAM and the page still appears. Users that must have internal RAM then fail. The system timer is one: `esp_timer.c:113` allocates internal only [R].
- Evidence: the lifetime minimum fell from 33,484 to 56 bytes between the Games and Actions pages; the largest block was 11,264 with Actions open and 25,600 again after it closed, which is the Actions page sitting in the middle of the last large block because every smaller hole was taken [M, `pagemem1.log`]. The owner's session reached 2,388 after opening Games by touch [M, `gamemem1.log`]. The reboot at 485 s was an abort in the Wi-Fi task at `phy_track_pll_init`, which is `ESP_ERROR_CHECK(esp_timer_create(...))` (`phy_common.c:170`) [R]: an internal allocation of about 50 bytes failed.
- Unproven: the split between the Games page alone and Games plus the next page. To settle it: fresh boot, `self.bench.heap_info` (note `total_free`), `self.page.show` with `name=games`, `self.bench.heap_info` again within 5 s, then `self.page.show` with `name=actions` and a third call. No guess is needed after that.

### 2. No admission check, and a budget that was never measured

`show_type` (`maipai_pages.cc:930`), `build_wall` (`maipai_apps.cc:461`) and the game start build without reading the free amount. The budget file holds placeholders for every page. The stress gate (`scripts/fw-stress.py`) opens no page and has never run with the private network client on (`docs/dev/resource-budget.md`, "Combined proof": all ten rows say not measured). The owner reached the failure in minutes because swiping to Games is an ordinary action that no check performs.

### 3. The private network client takes 20 to 47 KB of internal RAM and runs above the audio output

With the client on, the unit idles at 47 to 53 KB, which is at the 40,000 floor before any screen opens. Earlier trees idled at 86 to 90 KB without it [M, `memory-headroom-2026-11-16.md`]. Its tasks run at 5 and 7 on both cores [R]. Unproven: its cost on this build. Measure as in 1.1.

### 4. The old page lives on while the new one is built

`drop_page` calls `lv_obj_delete_async` (`maipai_pages.cc:221`), as do `maipai_apps.cc:1362` and `maipai_more.cc:75` [R]. The old tree is freed on the next screen pass, after the new page exists. This raises the peak by one page and lets a closed page receive a tap (the freeze fixed by patch UX14c). It is not the largest part of the 56 byte reading if the Games page alone is 30 KB.

### 5. Reply stutter: the audio output path is not protected (cause not measured)

Known [M]: gaps of 96 to 1,755 ms with packets waiting and decodes of 4 to 11 ms; pausing the face composer and the camera cut the longest gap to 157 ms. Candidates, in the order the priorities suggest:

1. `audio_output` at 4 waits behind the screen task (4), the servo task (4) and every task at 5 and above. A relay reconnect or a control reply of the private network client is a burst at 5 on each core.
2. `opus_codec` at 5 shares slices with the front end worker and the private network tasks.
3. A flash write stalls both cores for its whole length. The face composer writes the first frames to the store (`maipai_kit.cc:283`) and settings are saved at run time. Earlier notes ruled out flash reads, not writes.
4. The decoder is blocked, not starved: one mutex and one condition variable serve the input, decode and output tasks (`audio_service.cc:509`, `636`).

Only a trace settles this. Build kind devgap prints a `GAPWHO` line for each gap with the seven busiest tasks and the state of the two audio tasks. Steps, with no person at the robot: open the serial recorder, wait for the face, call `self.bench.say_test` with `seconds=30` and `silent=1` five times with the face on, then five times while `self.page.show` cycles pages. Read `opus=` and `out=` (1 means ready and starved, 2 means blocked) and the task with the most milliseconds. If the top task is a private network task, candidate 1 or 2 is proven; if `opus=2`, candidate 4.

### 6. A fault becomes a dead robot, not a report

The screen library's assert handler is `while(1);` (`lv_conf_internal.h:1495`; the config sets only the include, `CONFIG_LV_ASSERT_HANDLER_INCLUDE="assert.h"`) [R]. Patch SF291 turns the 10 s spin into a reboot, but the record says "watchdog", not which assert. A failed internal allocation is recorded nowhere.

### 7. Two events with no capture

- The freeze after pages and a game, with heap marks still arriving: the screen task was stuck or blocked while the system ran. A spin would have tripped the watchdog of SF291; a block does not, because only the idle tasks are watched. Not captured.
- The boot with the top row and no face: not captured. The face is composed by a worker about 12 s after boot from a kit read out of the store (`maipai_kit.cc:176-181`); a failure there leaves the row without a face.
- To capture both: the soak of 3(e), which reads `self.logs.read` and `self.character.status` after every boot and every failed step.

## 3. The redesign

Five layers. Each is a robot-neutral rule in a plain C core plus a thin adapter for this board (section 4).

### (a) A floor, a gate, and one way to change screens

- **Floors.** Internal free after any build at least 24,000 bytes and largest block at least 16,000: the numbers already in `schema/memory-budget.json`, read from the profile and never typed twice.
- **Gate.** Before any page, wall, sheet, game or face is built, the caller asks `mrb_admit(pools, item)`. The item's declared cost comes from the profile. The answers are ADMIT, DEGRADE (build the light form: fewer tiles, no card art) and REFUSE. A refusal shows: "Not enough memory to open Games. Go back to the face and try again, or restart the robot." The gate never lets a build start that would cross a floor.
- **One swap path.** A single function, run from the screen task's timer, deletes the old screen with `lv_obj_delete` (safe there: no event of that screen is running), asks the gate, then builds the new one. `show_type`, the walls, More and the sheet stop deleting on their own. A closed screen can no longer receive a tap.
- **Shed.** A one second timer reads the pools. Below 12,000 bytes internal it closes the open screen and returns to the face. Below 6,000 for three seconds it writes a record and restarts (owner question 3).
- Cost: about 250 lines of core and 150 of adapter; under 1 KB of RAM. Risk: a refusal the owner sees where a page used to open; step 1 makes that rare. Files: new `maipai_budget_core.h`, `maipai_budget_unit.cc`; edits in `maipai_pages.cc`, `maipai_apps.cc`, `maipai_more.cc`, `maipai_games.cc`, `maipai_kit.cc`.
- Verified without the owner: host vectors for the core; on the unit, a page tour by `self.page.show` with `self.bench.heap_info` after each page, the lowest reading at least 24,000; a new bench tool that holds internal RAM on purpose must produce the refusal text in `self.logs.read`.

### (b) Move large users out of internal RAM

| Change | Option or call | Frees | Speed cost and risk |
|---|---|---:|---|
| Screen library heap in PSRAM, with a byte cap | `CONFIG_LV_USE_CUSTOM_MALLOC=y` and one file modeled on the library's `src/stdlib/clib/lv_mem_core_clib.c` (`lv_malloc_core`, `lv_realloc_core`, `lv_free_core`, `lv_mem_monitor_core`, `lv_mem_test_core`, `lv_mem_init`, `lv_mem_deinit`) that calls `heap_caps_malloc_prefer(size, 2, MALLOC_CAP_SPIRAM \| MALLOC_CAP_8BIT, MALLOC_CAP_INTERNAL \| MALLOC_CAP_8BIT)` and counts bytes | every page and wall (30 KB and more for Games), plus 5 to 15 KB at idle [E] | Layout and style lookups read PSRAM through the 32 KB data cache. Expect page builds 1.3 to 2 times slower [E]; steady face frames change little because the face image is already in PSRAM. Must be measured with `self.face.bench_fps` and the governor's worst frame |
| Wi-Fi and network buffers may use PSRAM | `CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP=y` | up to tens of KB at traffic peaks [E] | lower peak throughput; measure with the network test tool and a reply trace |
| Cap the send buffers | `CONFIG_ESP_WIFI_DYNAMIC_TX_BUFFER_NUM=16` | halves the worst case (51 KB to 26 KB) [D] | camera stream may drop frames sooner |
| Display draw buffers in PSRAM | `buff_spiram = 1`, `buff_dma = 0` at `stackchan_display.cc:292` | 12,800 and a larger contiguous block (`docs/dev/heap-map-b47.md` estimates 37 to 40 KB) | each flush reads PSRAM; the 30 frames a second gate must be re-measured |
| Private network stacks in PSRAM | `xTaskCreatePinnedToCoreWithCaps(..., MALLOC_CAP_SPIRAM)` for the key manager (8,192) and UDP reader (4,096) | 12,288 | a task with a PSRAM stack must never read flash or saved settings (`scripts/psram-stack-lint.py`); needs a hand reading |
| Private network client on demand | start it only when the home network path fails (`docs/design/firmware-memory.md:30`) | 20 to 47 KB at home | first remote connection is slower; needs a clean stop (owner question 1) |

Lowering `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL` for the whole system is rejected: it would move small driver and kernel objects that interrupt handlers read while the cache is off.

### (c) Stream on demand, one resident at a time

What the code already does, and what it means for this idea:

- Program code runs from flash and costs no RAM. Moving page or game code into the asset store would save flash (the slot has room) and no internal RAM.
- Games are already data. Seven built-in packs of 1 to 4 KB are in the image; up to eight more load from the store (`maipai_games.cc:83-86`). A running game is one object with one draw callback and its state in PSRAM. Cost: 0.3 to 2 KB.
- Faces are already one resident kit in PSRAM, read from the store.
- The cost is in the lists: the Games page builds every tile of every game as objects, visible or not.

So the rule to add is "one resident item per class, with a cap", and the change that pays is how a list is drawn:

| | Compiled in, built from objects (today) | Compiled in, drawn (proposed) | Description read from the store |
|---|---|---|---|
| Internal RAM, Games page | 30 to 35 KB [E] | under 1 KB: one object, one draw callback, the model in PSRAM | same as drawn |
| Flash | in the image | in the image | saved from the image, spent in the store |
| Works with an empty store | yes | yes | no: needs a factory store image |
| Change without a firmware build | no | no | yes |
| Work | none | one draw routine shared by the Games page and both walls | a format, a signer, a reader, plus the draw routine |

Recommendation: draw the lists (the middle column). The same step did this for running games and cut 9 to 14 KB to under 2 KB (patch UX29). Reading page descriptions from the store is worth doing only for content that changes without a build; it is not a memory fix.

The loader that enforces the rule is generic: states EMPTY, ADMITTING, LOADING, READY, CLOSING; one resident per class (screen, face, game); a load proceeds in chunks of at most 4 KB per screen pass and pauses while a reply plays; a second request closes the first before it loads. Caps per item in the profile: a screen at most 4 KB internal and 256 KB PSRAM, a face kit at its pack limit, a game pack 4 KB. An item over its cap is refused at install time with the size and the cap in the message.

Verified: host vectors for the state machine; on the unit the page tour shows no page above its cap.

### (d) Keep the audio path fed

Rules, written as task classes in the profile so another board fills in its own numbers:

| Class | Tasks here | Priority band | Core |
|---|---|---:|---|
| Radio and system | Wi-Fi, timers, network stack | 18 to 23 | as the system sets |
| Audio output | `audio_output`, `opus_codec` | 9 and 8 | pinned to 1 |
| Audio input | `audio_input`, front end worker | 8 and 5 | 0 |
| Touch | `headtouch` | 7 | 1 |
| Network services | private network tasks | 4 at most | as today |
| Screen and motion | `taskLVGL`, `servo_step`, `stackchan` | 3 to 4 | 1 |
| Background | `kit_compose`, camera, `facedet`, `seek` | 1 to 2 | compose on 1, camera on 0 |

- On core 1 nothing runs above the audio output class, and the radio, the front end and the network stay on core 0. Decoding takes at most 18 percent of core 1 [D from 11 ms in 60], so the screen keeps the rest. Touch sampling moves from 10 to 7: still above the screen task, which is what patch DS04 needed.
- Never at or above the audio output class on its core: secure connection handshakes, face composing, camera encoding.
- No flash write while a reply plays: the store, saved settings and the face first frames wait for `maipai_reply_active()` to be false.
- Frame cap: the screen task does at most 30 ms of work per pass while a reply plays. The existing governor (`maipai_fx.cc:283-310`) becomes the generic frame-time governor and takes "reply active" as an input; it is not a second governor.
- The composer and the camera stay interruptible as patch SF290 made them (the composer naps, the stream skips captures).
- Target, measured: 20 replies from `self.bench.say_test` (`seconds=30`), half of them during a page tour, with zero gaps over 80 ms, `dec_slow=0`, and a worst screen frame under 60 ms during replies.
- Risk: raising two priorities before the trace exists could hide the real cause. Step 6 of the build order measures first.

### (e) Fail safe

- **Assert handler.** `LV_ASSERT_HANDLER` becomes a call that stores file and line in the crash record (`maipai_crash.cc`) and calls `abort()`, so the core dump in flash names the fault. Wiring: `CONFIG_LV_ASSERT_HANDLER_INCLUDE` points at our header and the build defines `LV_ASSERT_HANDLER`; confirm the exact form at build time.
- **No-memory record.** `heap_caps_register_failed_alloc_callback` stores size, capability and task name in the crash record. The next out-of-memory abort names its allocation.
- **Blocked screen task.** The screen task joins the task watchdog and is fed from a 250 ms screen timer. A blocked task, not only a spinning one, reboots with a record after 10 s.
- **Build gate.** `scripts/fw-stress.py` gains the page tour and fails below the floors; the train skill reads that verdict. A host test fails when a screen root is deleted with `lv_obj_delete_async`, when a task is created with a priority outside its class band, or when a patch adds a screen with no measured row in the profile.
- **Soak with the remote tools.** A script drives the lab host for 30 minutes: every name of `self.page.show` in random order, held 2 s each; every game from `self.game.list` through `self.game.start` and `self.game.stop`; `self.bench.say_test` every tenth step; `self.bench.heap_info` after every step. Pass: lowest internal free at least 24,000, largest block at least 16,000, `self.diag.run` answers "ok overall", the boot number in its `boot.reset` line does not change, `self.logs.read` reports `lost` 0. The 15 s heap marks stop after 20 minutes of uptime (`maipai_heapmark.cc:17`) and miss a page that is open for less than 15 s, so the soak reads `heap_info` and does not rely on the marks. The tools `self.page.bench_tap` and `bench_swipe` do not exist; the earlier stress runs that called them proved nothing.

### How this meets the platform rules

- The robot works alone: the gate, the loader and the governor run on the unit and need no host.
- A feature that is off costs no memory: the private network client off is 0 bytes [M, travel note]; the trace buffers of SF290 are allocated on first use; the budget core is tables in flash.
- Every firmware step runs the memory gate: each step below ends with the tour or the soak, and the profile row changes in the same patch as the cost.

## 4. What is generic and what is StackChan-only

The rule in `docs/design/repo-boundaries.md` and `AGENTS.md` stands: there is no shared robot code repo, and vendored copies are definitions and fixtures, never code. So the generic part is shared as a specification with test vectors, and each robot repo carries its own small core that must pass them.

| Part | Generic or StackChan | Where it lives | How another robot adopts it |
|---|---|---|---|
| Resource budget schema: pools (internal, PSRAM, DMA capable) with floors; owners with caps; item rows with cost per pool; CPU (cores, task classes with priority bands, frame-time caps) | Generic, data | proposed in `docs/plan/spec-proposals/` as version 2 of `memory-governor.schema.json` (it replaces that proposal, it does not sit beside it), then `commons/spec`, then the stamped snapshot in `host/spec-vendor/spec/` under `scripts/spec-drift-check.sh` | vendors the same snapshot |
| Decision vectors: pool readings plus a request, with the expected ADMIT, DEGRADE or REFUSE and reason; loader state traces; governor traces | Generic, fixtures | same path as the schema | runs its own core against them |
| Profile with this board's numbers | StackChan | `schema/memory-budget.json` grown to the version 2 shape (one file; the virtual unit and the ledger keep reading it) | writes its own profile file; a robot with no PSRAM split states the pools it has |
| Budget core: admission gate, floor check, one-resident rule, loader state machine, frame-time governor. Plain C, no hardware calls, no allocation | Generic logic, but the file is this repo's | `firmware` patch adding `main/hal/maipai_budget_core.h`; tests `host/tests/firmware/budget_core_test.c` and `host/tests/test_firmware_budget_core.py`, which replay the vendored vectors | writes its own core in its own language and passes the same vectors (owner question 2) |
| Profile header | Generated | `scripts/gen-budget-profile.py` turns the profile into `maipai_budget_profile.h` so no number is typed twice | its own generator |
| Board adapter: heap readings, the screen allocator counter, task creation by class, asset reads, the refusal text on screen | StackChan | `main/hal/maipai_budget_unit.cc` | its own adapter |
| Drawn lists, swap path, assert handler, watchdog feed | StackChan | the files named in section 3 | not shared |

The boundary: the core sees only numbers and enums (pool readings in, verdicts and next states out). Anything that names a heap, a task, a screen object or the store is adapter.

## 5. Build order

Each step is one patch and one verification run. "Side" says where it lands.

| Step | Change | Side | Verified by |
|---|---|---|---|
| 1 | Screen library heap in PSRAM with a byte counter (`CONFIG_LV_USE_CUSTOM_MALLOC=y`, one file). The cheapest change that removes the 56 byte minimum: pages can no longer take internal RAM whether one or two exist | StackChan adapter | page tour with `self.bench.heap_info`: lowest internal free at least 30,000 through Games then Actions; `self.face.bench_fps` not below the frame gate |
| 2 | Assert handler with a crash record, the no-memory record, the screen task on the watchdog | StackChan adapter | a new bench tool that forces a null assert; the unit reboots with file and line in the next hello |
| 3 | Schema version 2, vectors, the budget core and its host tests, the profile header generator | Generic spec and core; profile is StackChan | host tests only; no change on the unit |
| 4 | One swap path with synchronous delete, the gate before every build, the refusal text, the shed timer | StackChan adapter calling the core | tour and forced low-memory refusal as in 3(a) |
| 5 | The remote soak script, the measured page rows in the profile, the tour inside `fw-stress.py` and the train verdict | StackChan scripts; floors come from the generic schema | a 30 minute soak passes; the gate fails on a build with step 1 reverted |
| 6 | Stutter: run the `GAPWHO` trace with `say_test`, then task classes from the profile (priorities, pinning, no flash write during a reply, governor input) | Classes and governor generic; task creation StackChan | the target in 3(d) |
| 7 | Drawn lists for the Games page and both walls; the one-resident loader with caps | Loader generic; drawing StackChan | each list under its cap in the tour; golden frames unchanged |
| 8 | Private network client on demand, send buffer cap, Wi-Fi buffers in PSRAM, draw buffers in PSRAM, one option per run | StackChan config | idle free at least 80,000 at home; frame gate and a reply trace after each option |

Recommended first: step 1, then step 2 in the same train, so the next failure names itself.

## 6. Questions for the owner

1. **Private network client only when needed.** It costs 20 to 47 KB of internal RAM at home, where it is not used. May it start only when the home network path fails? The first connection away from home would take a few seconds longer.
2. **Sharing the core.** The current rule makes each robot write its own gate core and prove it with shared vectors (recommended, no rule change). The other choice is to let the plain C core travel in the spec snapshot as a reference file, which changes "definitions and fixtures, never code". Which one?
3. **Restart on a memory emergency.** If internal RAM stays under 6,000 bytes for three seconds after the open screen was closed, may the unit restart by itself (dark for about 15 s) so it never freezes?

## 7. Owner decisions (2026-12-02)

1. **Private network client: on demand, and not loaded at all when unused.** It starts only when the home network path fails, and a unit whose owner never uses it carries none of its code or memory (a build switch plus a runtime switch, both off by default, per the rule that an optional feature that is off costs nothing). The first connection away from home may take a few seconds longer. Step 8 changes from "on demand" to "optional, off by default, started on demand".
2. **Sharing the generic part: specification plus test vectors.** Each robot writes its own small core and proves it with the shared vectors. The plain C core does not travel as code, so no rule in `docs/design/repo-boundaries.md` changes.
3. **Restart on a memory emergency: yes, with a loop guard.** If internal RAM stays under 6,000 bytes for three seconds after the open screen was closed, the unit restarts itself once. It must never loop: the unit keeps a restart counter in RAM that survives a software restart (RTC memory), allows at most 2 emergency restarts in 30 minutes, and after the second it stays up with a plain refusal on screen ("Low memory: close a screen or restart the robot") and records the reason. The host's self-heal hold (`heal_hold`) already stops host-driven restarts after 3 in an hour; the two limits are separate and both stay. Step 2 carries this guard.
4. **Build order:** the owner asked to review this document before any build; nothing from section 5 is built yet.

## 8. Status and measurements, 2026-12-05

Built since section 5 was written: step 1 (patch SF292, screen library heap in PSRAM) and step 2 (patch SF293, assert record, no-memory record, emergency restart with loop guard) are on ORDER. SF316 replaced the Games list page, the 30,000 to 35,000 byte spike, with the Shortcuts page. Not built: schema version 2 and the full budget core (step 3), the one swap path (step 4), the soak script (step 5), the stutter classes (step 6, partly done by SF296 to SF301), the optional private network client (step 8).

Marks as in section 1: **[M]** measured on the unit or in a log, **[R]** read from a build output, **[D]** arithmetic.

### 8.1 Internal RAM, passive reading (live host log, no robot call)

Source: 15 second heap marks in `~/stackchan-models/hostdata/logs/host-launchd.log`, 2026-12-04 from 12:00, devgap images, 6 mark tags, about 270 marks (the marks stop 20 minutes after each boot). [M]

| Reading | Value | Floor |
|---|---:|---:|
| `internal_free` at idle, median of 71 marks (tag `t`) | 60,723 | 40,000 median |
| `internal_free` at idle, range | 53,399 to 86,239 | |
| `internal_free` across the websocket connect marks, median | 61,179 to 68,055 | |
| `internal_min` (lowest since boot) | 33,484, unchanged all day | 24,000 |
| `int_big` (largest block) lowest | 25,600 | 16,000 |

The lowest reading, 33,484, is the same figure the 2026-12-02 doc recorded at idle before any page opened, and it did not move across the marks of that day. Before SF292 it fell to 56 bytes in minutes. The freeze is fixed: every floor holds. [M]

Idle free still swings by 33,000 bytes (53,399 to 86,239) between marks. That swing is most likely the Wi-Fi and network buffers (send buffer count of 32; not isolated). Patch SF318 (buffers try PSRAM, send buffers 16) was tried and dropped, see 10.

### 8.2 Internal RAM per page

Measured with `scripts/fw-page-tour.py` through the lab host: `self.page.show` for each page, 5 s settle, `self.bench.heap_info` read twice (lower value kept), then back to the face. Table below.


Measured 2026-12-05 00:50 on the bench robot (`devgap` image, within 20 minutes after a restart so the 15 second heap marks were still running; the lab host log supplied them). The free figure is the lowest mark inside a 17.5 s window with the page open. [M]

| page | total_free | largest_free | vs face | after return |
|---|---:|---:|---:|---:|
| face (idle) | 73027 | 25600 | 0 | |
| clock | 79859 | 28672 | +6832 | 79847 |
| timers | 79819 | 28672 | +6792 | 79843 |
| shortcuts | 79839 | 28672 | +6812 | 79851 |
| actions | 79891 | 28672 | +6864 | 79883 |
| frame | 79887 | 28672 | +6860 | 73191 |
| tiles | 79883 | 28672 | +6856 | 79875 |
| sheet | 79883 | 28672 | +6856 | 79883 |
| games_wall | 79887 | 28672 | +6860 | 73179 |
| apps_wall | 79843 | 28672 | +6816 | 79843 |
| settings | 79847 | 28672 | +6820 | 79867 |
| wifi | 79851 | 28672 | +6824 | 79875 |
| more | 73215 | 25600 | +188 | 79891 |
| game memory | 79859 | 28672 | +6832 | 79603 |
| game molepop | 77879 | 28672 | +4852 | 78767 |

Reading: no page or game costs internal RAM. Every row sits between 73,000 and 80,000, the same two values the face alone swings between (73,027 and about 79,860, a 6,800 byte step that comes and goes by itself, so the "vs face" column is that step and not a page cost). The lowest reading anywhere was 73,215 and the largest block never fell below 25,600. Before SF292 the Games page alone took 30,000 to 35,000. Lifetime minimum stayed 33,484.

The `self.bench.heap_info` tool is not in this image, so the tour reads the marks instead (`scripts/fw-page-tour.py --marks LOG`). It cannot see a page open for less than 15 s, so it cannot prove a lower bound for a quick tap; the soak of step 5 still has to.

### 8.3 Flash and partitions

App slot `ota_0` and `ota_1`: 5,177,344 bytes each (0x4F0000). Assets partition: 6,225,920 bytes (0x5F0000). [R, `partitions.csv`]

| Image | Size | Of the slot | Free | Rule |
|---|---:|---:|---:|---|
| `devgap` (what the bench robot runs, build 2026-12-05 00:00) | 3,944,176 | 76.2 percent | 23.8 percent | at least 20 percent free: passes. The OTA check allows 80 percent (4,141,875): 197,699 bytes of room |
| `bench` (adds the 1.29 MB font data and test tools) | 4,355,344 | 84.1 percent | 15.9 percent | fails the 20 percent rule and the OTA limit, so a bench image goes by cable only |

[M for the sizes, R for the limits.]

Where the `devgap` app image goes (linker map, `idf_size --archives`) [R]:

| Part | Bytes | Note |
|---|---:|---|
| `libmain.a` (our code, stock apps, compiled-in pictures and data) | 1,276,437 | one third of the image |
| screen library | 309,094 | |
| `libesp_stdio` | 279,690 | |
| compiled fonts (`xiaozhi-fonts`) | 248,167 | |
| `libdl_lib` (neural network runtime for face detection) | 189,343 | |
| audio codecs | 170,867 | |
| Wi-Fi (`net80211`) | 161,315 | |
| TLS crypto | 119,510 | |
| Code run from flash / read-only data | 2,647,424 / 1,086,424 | |

Static internal RAM of the same build [R]: code and vectors that run from RAM 87,399, `.data` 30,164, `.bss` 53,848; total 172,439 of 341,760 (50.5 percent), 169,321 left for the heap. Largest owners: `libmain` 31,295, flash driver 15,763, kernel 10,367, picture decoder 10,247, Wi-Fi 9,178, face detection runtime 7,733.

Assets partition, `devgap` image: 3,175,543 bytes (51 percent), 3,050,377 free. The `bench` image carries 4,463,226 (72 percent). Contents of the larger one [M, parsed from `generated_assets.bin`]:

| Item | Bytes | Kind |
|---|---:|---|
| `srmodels.bin` (spoken-stop command model `mn5q8_en` and its index) | 2,469,827 | kernel, K12 |
| `font_noto_sans_common_20_4.bin` | 1,287,460 | bench image only |
| seven stock app icons (`icon_*.bin`, 84,612 each) | 592,284 | stock apps |
| `setup_stackchan_front_view.bin`, `app_center_bg.png` | 88,198 | stock apps |
| small icons (battery, Wi-Fi, bell, home, indicators) | about 23,000 | status row |
| sounds (`camera_shutter.ogg`, `new_notification.ogg`, compiled in) | 8,264 | |
| game packs (7 built-in `.mpk`) | 17,828 | in the image |
| face kit pack (installed from the host) | 19.6 KB pack, 149,721 B composed frames in PSRAM | store |

## 9. What is stored on the robot, and what could stream

Rule for the column "Safe to stream": the robot is complete without a hub. Basic behavior stays local (face, ring, timers, alarms, privacy, stop word, a clock, the games it ships with). An extra may stream or install on demand only if the robot shows a plain message and hides it when the host is away.

| Item | Where it sits now | Flash | RAM | Safe to stream? | Verdict |
|---|---|---:|---|---|---|
| Stop-word command model (`srmodels.bin`) | assets partition | 2.47 MB | PSRAM while the model runs | No: a kernel feature that must work with no host (decision 15, K12) | Keep. Smaller command set is the cut-list item 1 and needs a decision from the owner |
| App icons and backgrounds of the stock apps | assets partition | 0.68 MB | none until an app opens | Yes if the stock apps (dance, espnow controller, ezdata, AI agent, setup) are extras | Candidate: install on demand with the app, or drop the apps. Needs the owner's list of which stock apps stay |
| Large font (`font_noto_sans_common_20_4`) | assets partition, bench image only | 1.29 MB | read in place, none | Not in the shipping image | Nothing to do |
| Compiled fonts (`xiaozhi-fonts`) | app image | 0.25 MB | none | No: the status row and clock need them with no host | Keep. Cut list items 2 and 3 apply (subsets) |
| Game packs (7 built-in, 8 more from the store) | image / store | 17.8 KB total | 0.3 to 2 KB while a game runs | Already data. Streaming 18 KB saves nothing worth the code | Leave as is. The numbers do not justify a streaming path |
| Game art and sounds | rendered at run time into PSRAM | none | 1 to 6 KB each, PSRAM | Already on demand | Nothing to do |
| Face kit and expression frames | store (19.6 KB pack) | 19.6 KB | 149,721 B PSRAM, zero internal | Already one resident kit, loaded from the store | Nothing to do |
| Sound clips (shutter, notification) | app image | 8 KB | none | No: cues work with no host | Keep |
| Phrase clips and speech | host speaks, robot plays | none | stream buffers | Already streamed | Nothing to do |
| Language data | host side | none | none | Already host side | Nothing to do |
| Face detection runtime and model | app image (`libdl_lib` 189 KB) plus model data | about 0.2 MB | `facedet` task stack in PSRAM, buffers PSRAM | Vision is tier 2, camera frames already go to the host | Candidate: compile out when the owner turns the camera off for good; a build switch, not a stream |
| Wi-Fi portal page, MQTT, IPv6, certificate bundle | app image | cut list items 4 to 8, 10 to 70 KB each | small | Not streamable | Cut list, unchanged |

Finding: the robot stores almost nothing that a host could stream and still leave the robot whole. What is big (the stop-word model, fonts, the radio and screen libraries) is either a kernel feature or code. What is streamable (games, faces, sounds, speech, language, vision frames) is already small, in PSRAM, or already streamed. The one block with a real saving left is the stock app icon set (0.68 MB of flash, no RAM), and that is a flash saving only.

## 10. Verdicts, 2026-12-05

| Item | Verdict | Reason |
|---|---|---|
| One resident item per class, streaming games and extras | SKIP | Games are 17.8 KB of data in total, a running game 0.3 to 2 KB, one face kit is already resident, the numbers in 8.2 show no page cost. Nothing to save |
| Per-page cap and a free-memory check before a page is built (step 4, small form) | SKIP for now | With the screen heap in PSRAM no page moves internal RAM (8.2), so the gate would never fire in the field; the emergency guard of SF293 already covers a low-memory fault. Revisit if a page ever shows a cost above 4 KB in the tour |
| Wi-Fi and network buffers in PSRAM, send buffers 32 to 16 (SF318) | DROPPED after a 12 minute soak, 2026-12-05 | Build 12702 (`CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP=y`, `CONFIG_ESP_WIFI_DYNAMIC_TX_BUFFER_NUM=16`): idle `internal_free` was steady (47,455 to 54,339, median 54,143, 47 marks) but lower than the build without it (53,399 to 86,239, median about 60,700), and the lifetime minimum fell to 22,728, under the 24,000 floor (33,484 without). No reset. Replies were not tested (`self.bench.say_test` is not in this image). Worse on the number that matters, so not landed. If tried again: change only the send buffer count and leave the PSRAM option off |
| Stock app icons (0.68 MB flash) | owner decision | Needs the list of stock apps that stay |
| Spoken-stop model out of assets (2.47 MB) | owner decision | Cut-list item 1, needs the smaller command set |

The page tour (`scripts/fw-page-tour.py`) is the standing measurement: run it after any change that adds a page, with the lab host up and the robot lease held.

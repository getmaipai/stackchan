# The largest internal block: why it falls from 36,864 to 25,600 bytes

Measured on the robot (build 12270): right after a restart the largest free block of internal RAM is 36,864 bytes and stays there for at least ten idle minutes. After an hour with voice turns and a pack install it is 25,600 bytes, which is 1,600 bytes over the 24,000 byte floor. The fall is 11,264 bytes. This page lists what the code allocates in internal RAM that stays alive, and what has not been found yet.

## Internal allocations that stay alive (read from the code)

| What | Size | Where | When |
|---|---|---|---|
| Main task stack | 6,144 | `CONFIG_ESP_MAIN_TASK_STACK_SIZE` | boot |
| `audio_input` task stack | 4,096 | `audio_service.cc:134` (core 0) | boot |
| `audio_output` task stack | 4,096 (2,048 in one variant) | `audio_service.cc:143` | boot |
| `opus_codec` task | stack 24,576 in PSRAM, its control block internal (about 300) | `audio_service.cc:180` | boot |
| Wake word encoder task | stack 24,576 in PSRAM, control block internal | `afe_audio_engine.cc:616` | first wake word, kept |
| Audio decoder (Opus) state | not read from a header; size set by the codec library | `audio_service.cc:60` (boot), re-opened at `:664` when the server asks for another rate | boot, then on a rate change |
| Output resampler state | library size | `audio_service.cc:672`, only when the decoder rate differs from the codec rate | with the decoder |
| Wake word encoder state | library size, freed after each wake word | `afe_audio_engine.cc` lambda | every wake word |
| I2S buffers and codec | driver size | codec start in `Initialize` | boot |
| `fwupdate` task stack (transient) | 10,240 | `maipai_update.cc` | during an update |
| `assetbig` task stack (transient, one at a time since SF196) | 8,192 | `maipai_assets.cc` | during an install |

## What is not known

Nothing in this list is made after the first ten minutes of an idle robot, yet the block falls after use. The likely causes, in order: (1) the decoder and its resampler are closed and opened again when the host's first reply uses another sample rate or frame length (`SetDecodeSampleRate`), which moves long-lived blocks into the big free block; (2) the first wake word creates the wake word encoder task control block and the encoder state; (3) network buffers (TCP, TLS) that grow with the first long reply. None is measured. Moving an allocation to PSRAM needs one of them to be named first.

## How it is measured

Patch SF232 (development images only) sends the host the event `heap_mark` with the internal free bytes, the lowest ever and the largest block: every 15 seconds for the first 20 minutes, at every wake word (`wake`) and at the first reply packet of a turn (`first_reply_packet`). The lab log then shows which step moves the block. When the step is known, the fix is one `heap_caps` call with `MALLOC_CAP_SPIRAM` or a task with a PSRAM stack and a host test that reads the flag from the patch.

## Findings of 2026-11-21 (builds 12340, 12381, 12391)

- Fresh boot marks (dev builds): the largest internal block is 40,960 B at `ws_before_create` and `ws_created`, and falls inside the websocket `Connect()` to 31,744 B on build 12340 and to 25,600 B on builds with the SF228 layer view (12370, 12381, 12391). The value holds for 27 minutes idle and does not move at a reconnect, a compose end or a layer build.
- Not the cause: the old socket overlap (SF236 removes it, no change), task stacks (high-water marks at the hello, bytes unused of 4,096: `tcp_receive` 1,320, `ws_reconnect` 1,596; main 3,100 of 6,144), mbedtls buffers (already external by `CONFIG_MBEDTLS_EXTERNAL_MEM_ALLOC`).
- Between 12340 and 12381 the patches that could touch the window: SF228b (kit face layer view: `build_ui` creates 8 LVGL objects on the first kit tick, which can run while the socket connects at uptime 4 s). The next build carries heap marks around `build_ui` and the layer build (`kit_ui_before`, `kit_ui_after`) to decide.
- Margin: 25,600 B against the 24,000 B floor is 1,600 B and stable. All V2 state (sprites, spring state, positions) is PSRAM.

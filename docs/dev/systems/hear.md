# Hearing

System `hear`, layer 2 (Voice). Owner: firmware track. State on StackChan: designed.

The one reader of the mics. Hears the wake word, opens a listening window and honors mute.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L2_VOICE` |
| Loads | always |
| Memory and CPU budget | internal 10 KB, dma 4 KB, psram 224 KB, flash 50 KB, cpu 35% (cap) |
| Capabilities | mic, physical_mute |

Never:

- capture while muted
- send audio outside a turn
- allow a second reader of the mics

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Mic capture and taps (`hear.mics`) | driver | built | `self.bench.inject`, `self.bench.noise`, `self.bench.mic3_check` | none | `host/tests/test_measure_wake_doa.py` |
| Wake word engine (`hear.wake`) | service | built | none | `wake_seen`, `wake_selftest` | none yet |
| Wake word model (`hear.wake_model`) | asset | built | none | none | none yet |
| Listening window and pre-roll (`hear.window`) | service | designed | none | `listen_ended` | none yet |
| Mute (`hear.mute`) | service | built | `self.privacy.set`, `self.privacy.get`, `self.privacy.set_policy`, `self.media.listen`, `self.bench.idle_stream` | `mute` | none yet |

Design notes: `docs/design/foundation/70-voice-wake-and-listening.md`.


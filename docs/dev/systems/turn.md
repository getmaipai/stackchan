# Turn state

System `turn`, layer 2 (Voice). Owner: firmware track. State on StackChan: designed.

The one state of a conversation turn (idle, listening, thinking, speaking), its id and who opened it. No second copy anywhere.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L2_VOICE` |
| Loads | always |
| Memory and CPU budget | internal 1 KB, dma 0 KB, psram 0 KB, flash 10 KB, cpu 0% (cap) |
| Capabilities | none |

Never:

- be copied into a second flag
- let a lower layer set it
- hold audio

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Turn state and id (`turn.state`) | service | designed | none | `turn_state` | `host/tests/test_stackchan_listen_guard.py` |
| Host voice turn bridge (`turn.bridge`) | adapter | built | none | none | `host/tests/test_stackchan_turn.py`, `host/tests/test_turn_client.py`, `host/tests/test_speaker_evidence_turn.py`, `host/tests/test_turn_caption_only.py` |
| Follow-up window without the wake word (`turn.follow_up`) | behavior | built | none | none | `host/tests/test_followup.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/design/foundation/70-voice-wake-and-listening.md`.


# Base link

System `baselink`, layer 1 (Foundation). Owner: firmware track. State on StackChan: reserved.

Reserved slot for a wheeled base with its own processor. Not built and not designed; it keeps room in the budget and a name for the frames.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_BASE_LINK` |
| Loads | reserved |
| Memory and CPU budget | internal 4 KB, dma 0 KB, psram 8 KB, flash 30 KB, cpu 2% (cap) |
| Capabilities | base |

Never:

- be on by default
- override a stop the base reports itself
- let anything but Motion send the base a move

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Transport (send, on_frame, state) (`baselink.transport`) | driver | reserved | none | `base_state` | none yet |
| Base frames and stop report (`baselink.frames`) | service | reserved | none | `base_stop` | none yet |

Design notes: `docs/design/foundation/ARCHITECTURE.md`.


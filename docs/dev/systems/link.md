# Link to the host

System `link`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

Owns the socket, the session, the reconnect schedule and the tool table between the robot and its paired host. It reads the key; it does not hold the pairing record.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION and CONFIG_MAIPAI_LINK_PSK` |
| Loads | always |
| Memory and CPU budget | internal 18 KB, dma 0 KB, psram 64 KB, flash 80 KB, cpu 10% (cap) |
| Capabilities | none |

Never:

- act on a frame itself (it hands it to the owner)
- talk to anything but the paired host
- assume it is the only link or the only radio user

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Socket, session and reconnect (`link.session`) | service | built | none | `link_up`, `link_down` | `host/tests/firmware/linkurl_core_test.c`, `host/tests/test_fw_link_mode.py` |
| Tool table (`link.tools`) | service | built | none | none | `host/tests/test_vu_tools_link.py` |
| Encrypted link (TLS-PSK) (`link.psk`) | driver | built | `self.link.set_encrypted`, `self.bench.link_selftest` | none | `host/tests/firmware/linkkey_core_test.c`, `host/tests/test_stackchan_link_psk.py`, `host/tests/test_link_key_vector.py` |
| First-frame link proof (`link.proof`) | service | built | none | `proof_rejected` | `host/tests/firmware/link_proof_core_test.c`, `host/tests/test_link_proof.py`, `host/tests/test_link_proof_vector.py`, `host/tests/test_plain_link_proof_gate.py` |
| Host link client and state machine (`link.host_state`) | adapter | built | none | none | none yet |
| Host discovery and address walk (`link.host_discovery`) | adapter | built | none | none | none yet |

Design notes: `docs/design/encrypted-link.md`, `docs/design/link-proof.md`, `docs/design/sealed-key.md`, `docs/design/foundation/ARCHITECTURE.md`.


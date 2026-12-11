# Network

System `net`, layer 1 (Foundation). Owner: firmware track. State on StackChan: designed.

Gets the robot onto a network and keeps it there. Link rides on top and never touches the radio.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | not measured yet |
| Capabilities | lan, network |

Never:

- open the hotspot unless asked
- show or log a password
- keep setup memory after setup ends

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Wi-Fi station (`net.wifi`) | driver | built | `self.wifi.switch`, `self.network.test` | `net_up`, `net_down` | `host/tests/test_measure_wifi_cycle.py` |
| Saved networks (`net.saved`) | service | built | `self.wifi.add`, `self.wifi.forget`, `self.wifi.list_saved` | none | `host/tests/test_settings_p_network.py` |
| Reconnect policy (`net.reconnect`) | service | designed | `self.network.prefer_tailnet` | `net_path` | `host/tests/firmware/netpath_core_test.c` |
| Setup hotspot and page (`net.portal`) | service | built | none | `net_setup` | none yet |
| Travel path (private network) (`net.travel`) | service | built | `self.tailnet.set`, `self.tailnet.status`, `self.tailnet.seal_challenge`, `self.tailnet.set_sealed` | none | `host/tests/test_network_tabs.py` |
| Wi-Fi join failure screen (`net.wifidiag`) | service | built | none | none | `host/tests/test_firmware_wifidiag_patch.py` |

Design notes: `docs/design/foundation/50-adoption-and-pairing.md`.


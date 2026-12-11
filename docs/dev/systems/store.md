# Storage

System `store`, layer 1 (Foundation). Owner: firmware track. State on StackChan: designed.

Owns flash and settings: the settings store, the on-robot preference table, the signed asset store and the write queue. No other system writes flash.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 5 KB, dma 4 KB, psram 16 KB, flash 20 KB, cpu 2% (cap) |
| Capabilities | none |

Never:

- run on a PSRAM stack
- write between wake and the end of the reply
- let any other file call a flash or settings write

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Storage worker and settings store (`store.worker`) | service | designed | none | `storage_saved`, `storage_failed` | none yet |
| Preference table (`store.prefs`) | service | built | `self.prefs.get`, `self.prefs.set` | none | `host/tests/firmware/prefs_core_test.c`, `host/tests/test_firmware_fx_cores.py` |
| Asset store (`store.assets`) | service | built | `self.assets.install`, `self.assets.data`, `self.assets.commit`, `self.assets.abort`, `self.assets.list`, `self.assets.remove`, `self.assets.swap`, `self.bench.asset_use` | none | `host/tests/firmware/assets_core_test.c`, `host/tests/test_asset_transport.py`, `host/tests/test_virtual_unit_assets.py` |
| Host asset delivery and signing (`store.assets_host`) | adapter | built | none | none | `host/tests/test_assets.py`, `host/tests/test_asset_transport.py`, `host/tests/test_assets_sim_ed25519.py` |
| Host preference table (`store.prefs_host`) | adapter | built | none | none | `host/tests/test_settings_p_system.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/dev/memory-budget.md`, `docs/dev/virtual-unit-assets.md`.


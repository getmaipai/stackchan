# Diagnostics

System `diag`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

Holds the list of self-checks, builds the health report and the support bundle. Each system registers its own checks, so this never calls up a layer.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 0 KB, dma 0 KB, psram 0 KB, flash 20 KB, cpu 1% (cap) |
| Capabilities | diagnostics, health |

Never:

- call a higher layer
- run a check that allocates over its row
- run during a turn

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Self-check list (`diag.checks`) | service | built | none | `health` | `host/tests/firmware/diag_core_test.c` |
| Support bundle (`diag.bundle`) | service | built | `self.diag.run` | none | `host/tests/firmware/diag_bundle_test.c` |
| Host health document (`diag.host_health`) | adapter | built | none | none | `host/tests/test_plain_health.py`, `host/tests/test_service_and_health.py` |

Design notes: `docs/design/foundation/60-logging-and-safeguards.md`, `docs/design/foundation/ARCHITECTURE.md`.


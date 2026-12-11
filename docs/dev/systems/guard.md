# Safeguards

System `guard`, layer 1 (Foundation). Owner: firmware track. State on StackChan: designed.

Keeps the robot alive and reachable: restart guard, crash dumps, the busy list, memory pressure and task beats. A feature that cannot start safely is refused, never tried.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 1 KB, dma 0 KB, psram 0 KB, flash 30 KB, cpu 1% (cap) |
| Capabilities | system |

Never:

- reach up to stop a feature (it publishes the level and each system sheds its own load)
- let an extra block the update path
- count a software restart as a panic

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Restart guard and boot reason (`guard.heal`) | service | built | `self.system.restart` | `boot` | `host/tests/firmware/heal_core_test.c`, `host/tests/test_restart_safe.py` |
| Crash dump and crash info (`guard.crash`) | service | built | `self.system.crash_info`, `self.system.crash_ack` | `boot_core` | `host/tests/firmware/crash_core_test.c`, `host/tests/test_crash_dump_any_reset.py`, `host/tests/test_fw_coredump_summary.py`, `host/tests/test_crash_lint.py` |
| Device mode and safe mode (`guard.safemode`) | service | designed | none | `safe_mode` | none yet |
| Busy list (`guard.busy`) | service | designed | none | none | none yet |
| Memory pressure and admission (`guard.pressure`) | service | designed | none | `pressure` | none yet |
| Task beats (`guard.beat`) | service | designed | none | none | none yet |
| Host worker watchdog and health page (`guard.supervisor`) | adapter | built | none | none | `host/tests/test_service_and_health.py`, `host/tests/test_plain_health.py` |

Design notes: `docs/design/foundation/60-logging-and-safeguards.md`, `docs/design/foundation/ARCHITECTURE.md`.


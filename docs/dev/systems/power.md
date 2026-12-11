# Power

System `power`, layer 1 (Foundation). Owner: firmware track. State on StackChan: built.

Reads the battery and the cable, runs the low battery ladder and the keep-awake rule. It reports; the limiter and Display decide what moves or dims.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 1 KB, dma 0 KB, psram 0 KB, flash 10 KB, cpu 1% (cap) |
| Capabilities | battery, power |

Never:

- decide what moves or dims
- take cable in to mean at a desk on wall power

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Battery and cable reader (`power.battery`) | driver | built | `self.battery.get_status` | `power` | `host/tests/firmware/power_core_test.c`, `host/tests/test_measure_battery.py` |
| Low battery ladder (`power.ladder`) | behavior | built | `self.battery.simulate` | `low_battery` | `host/tests/test_power_ladder.py` |
| Keep awake (`power.keepawake`) | service | built | `self.power.keep_awake` | none | `host/tests/test_stackchan_power_idle.py` |
| Bench power probe and log (`power.probe`) | service | built | `self.bench.power_probe`, `self.bench.power_log` | none | `host/tests/test_fw_power_run.py` |
| Power model table (`power.model`) | asset | built | none | none | `host/tests/test_power_model.py` |
| Robot power cycle script (`power.cycle`) | adapter | built | none | none | `host/tests/test_power_cycle.py` |

Design notes: `docs/dev/battery-and-power.md`, `docs/design/power-model.md`, `docs/design/power-cycle.md`, `docs/design/foundation/ARCHITECTURE.md`.


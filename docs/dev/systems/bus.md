# Events and logging

System `bus`, layer 1 (Foundation). Owner: firmware track. State on StackChan: designed.

The one way facts move up and out: the event table, the queue, the dev log ring and the heap marks. Systems publish, the host drains.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L1_FOUNDATION` |
| Loads | always |
| Memory and CPU budget | internal 4 KB, dma 0 KB, psram 16 KB, flash 30 KB, cpu 3% (cap) |
| Capabilities | log |

Never:

- run a subscriber on the publisher's task
- write flash itself
- log per audio frame, drawn frame or servo step

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Event table and queue (`bus.events`) | service | built | `self.robot.get_events` | none | `host/tests/test_boot_diagnostic_lines.py`, `host/tests/test_pickup_events_host.py` |
| Dev log ring (`bus.logring`) | service | built | `self.logs.read` | none | `host/tests/firmware/logring_core_test.c`, `host/tests/test_dev_logs.py` |
| Heap marks and heap bench (`bus.heapmarks`) | service | built | `self.bench.heap_info`, `self.bench.heap_trace` | `heap_mark`, `task_stacks` | `host/tests/test_heap_marks.py`, `host/tests/test_heap_mark_log.py`, `host/tests/test_mcp_heap_logs.py` |
| Memory floor events (`bus.memreport`) | service | designed | none | `mem` | none yet |
| Host log setup and dev log reader (`bus.host_logs`) | adapter | built | none | none | `host/tests/test_log_noise.py`, `host/tests/test_dev_logs.py` |

Design notes: `docs/design/foundation/60-logging-and-safeguards.md`, `docs/design/foundation/ARCHITECTURE.md`.


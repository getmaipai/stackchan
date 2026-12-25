# Timers

System `timers`, layer 3 (Body). Owner: firmware track. State on StackChan: built.

Keeps the timer and alarm list on the robot and saved to storage, so a ring fires with the host off.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L3_BODY` |
| Loads | always |
| Memory and CPU budget | internal 2 KB, dma 0 KB, psram 0 KB, flash 40 KB, cpu 1% (cap) |
| Capabilities | none |

Never:

- need the link to ring
- draw its own countdown

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Timer and alarm list (`timers.list`) | service | built | `self.timer.set`, `self.timer.alarm`, `self.timer.cancel`, `self.timer.list`, `self.timer.snooze`, `self.robot.create_reminder`, `self.robot.get_reminders`, `self.card.clear` | `timer_fired`, `timer_ended`, `timer_missed` | `host/tests/test_stackchan_timers.py`, `host/tests/test_other_unit_timers.py` |
| Ring and stop (`timers.ring`) | behavior | built | `self.timer.stop`, `self.robot.stop_reminder` | none | `host/tests/test_stackchan_timers.py` |
| Voice alarms and timers with no model (`timers.voice`) | adapter | built | none | none | `host/tests/test_alarm_wiring.py`, `host/tests/test_stackchan_alarm_commands.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`.


# Unit panic and hang, 2026-12-07

Status: analysis only. Nothing was flashed, no lease was taken, no fix is built.

## Evidence (host log `host-launchd.log`, unit boot lines)

- Watchdog resets are old, not new. Between 2026-12-02 and 2026-12-04 the unit logged six resets with last task `audio_input@c0` (task_wdt on 12-02 11:31, 12:58; panic on 12-02 18:09, 20:22; panic 12-03 13:26; panic 12-04 10:38) and one with `esp_timer@c0` (12-02 12:19). Patch SW01 did not exist yet.
- The 2026-12-07 reset: `boot reason=4 panic last_task=IDLE0@c0+9171s boot_n=210` at 15:28:35. The unit had run about 3 h 20 min since its 12:07 boot.
- Right before it: the last `aec trace` line was 15:28:26 (feed drops 0, feed return 1024, healthy). At 15:28:19 a `vision post purpose=scene` was `unreachable`. After 15:28:26 the unit went silent for 8 s, then the socket closed (15:28:34 "connection closed during a session"), the host's self-heal hold came on (3 self-restarts this hour), and the unit rebooted.
- The earlier hang: at 12:02 the unit kept its socket but stopped answering; it rebooted at 12:07 (uptime 60 s at 12:07:34). Uptime before that was 182970 s (about 51 h), so that run predates build 13523.
- The unit was idle (not speaking) when the 15:28 panic hit, so the speaking-time path of SW01 was not running at that moment.

## Ranked causes

1. Core 0 starvation by the audio input task (high confidence it is the family; medium on the exact trigger). Every earlier reset names `audio_input@c0`; IDLE0@c0 is the same symptom seen from the other side (a core 0 task never yields, so the idle task cannot feed the task watchdog). It happens after hours of uptime, which points to a slow resource condition rather than one bad call.
2. Camera or scene upload load on core 0 (medium-low). The scene post was failing (`unreachable`) 15 s before the panic; a blocking or retrying network call while the AFE feed runs raises core 0 load. Not proven: earlier panics have no such line.
3. SW01 (speaking-time uplink, build 13523) (low). It only changes behavior while speaking with Stop words on, and the 15:28 panic was idle. It cannot explain the 12-02 to 12-04 resets. It should still be watched: it keeps the AFE running during speech, which adds core 0 work.
4. AEC feed (low). Trace lines show zero feed drops and a steady 1024 return up to the last second.

## Fix plan (not done)

1. Capture the cause: enable the core dump read already in `scripts/fw-coredump.py` on the next unattended dev flash and read the backtrace after the next panic. Without it, causes 1 and 2 cannot be told apart.
2. Make the scene post non-blocking and bounded on the unit: a short timeout and no retry loop while `audio_input` is running (find the post code via `docs/design/CODEMAP.md`, then the vision post patch).
3. Give `audio_input` a bounded loop yield (`vTaskDelay(1)` after each feed when the queue is empty) and log a `heap_mark` plus stack high-water for `audio_input` every 10 minutes so growth is visible before a reset.
4. Run `bash scripts/verify.sh fw` for each patch (memory gate). Flash only with the lease and the owner's go.

## What this does not prove

The root cause. No backtrace was captured, so every ranking above is from log timing alone.

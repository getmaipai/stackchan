# Time source (patch SF135)

Where the robot takes the time from. Default `host`: the paired host sets the clock with `self.clock.set` and the robot contacts no time server. (Before this patch SNTP was already off unless the build set `STACKCHAN_NTP_SERVER`; that build value is now only the fallback while nothing is saved.)

| Tool | What it does |
|---|---|
| `self.time.get_source`, `self.time.status` | Answer `{ok, source, last_sync_age_s, offset_ms, error}`. Age and offset are `null` until a server answered. `error` is `none`, `network_down`, `no_reply` (no answer 120 s after the choice) or `stale` (last answer older than 3 hours). The host source never reports an error. |
| `self.time.set_source {"source": "host"}` or `{"source": "<address>"}` | Saves the choice in NVS (`mp_time/src`) and applies it at once, no restart. An address is a server name or an IP of at most 63 characters; anything else is refused with `source_empty`, `source_too_long`, `source_bad_character` or `source_not_an_address`. |

Feature word: `time_source` in `self.version.get` features.

The offset is how far the clock moved at a sync (milliseconds, positive when the robot was behind). It is known from the second sync on; the first sync has nothing to compare with.

Privacy: a public server is contacted only after the owner chose it, and only that one. The row is in `docs/dev/egress-table.md`. Pure logic: `maipai_timesrc_core.h`, tested by `host/tests/firmware/timesrc_core_test.c`.

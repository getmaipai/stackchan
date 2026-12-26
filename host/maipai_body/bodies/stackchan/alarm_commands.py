"""Voice alarms and timers with no model: the words and the cancel rule are the shared ones (``maipai_bot_host.initiative.voice_timers``).

The unit keeps and rings the alarms itself (firmware patches 090 to 094); ``AlarmControl`` is handed the host's ``TimerService``,
which is the seam. Nothing here is sent anywhere.
"""

from maipai_bot_host.initiative.voice_timers import (  # noqa: F401
    RECENT_S,
    AlarmCommand,
    AlarmControl,
    parse_alarm_command,
    say_time,
)

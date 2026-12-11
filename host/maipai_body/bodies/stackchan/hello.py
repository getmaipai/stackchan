"""Quick Actions "Say hi": the unit sends the device event ``page_hello`` and the robot says a short greeting.

The unit draws the happy face and the chime itself (firmware patch UX40) and cannot speak a greeting alone, so
it asks its host. The host says one line from a small pool in the screen language the unit sent, never the
same line twice in a row. Muted or in full quiet it says nothing (the unit still shows the face and the words).
A turn that is busy is retried for a few seconds, then the greeting is dropped: a late "hi" is worse than none.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping

logger = logging.getLogger("maipai_body.bodies.stackchan.hello")

EVENT = "page_hello"
RETRY_FOR_S = 4.0
RETRY_EVERY_S = 0.5

GREETINGS = {
    "en": ("Hi!", "Hello there!", "Hey, hi!", "Hi, friend!"),
    "es": ("Hola!", "Hola, amigo!", "Hola, que tal?", "Hey, hola!"),
}


class Greeter:
    """Says one greeting per ``page_hello`` event. ``say(text)`` returns True once the line was spoken."""

    def __init__(
        self,
        *,
        say: Callable[[str], bool],
        silenced: Callable[[], bool] = lambda: False,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        background: bool = True,
    ) -> None:
        self._say = say
        self._silenced = silenced
        self._clock = clock
        self._sleep = sleep
        self._background = background
        self._last: dict[str, str] = {}
        self._lock = threading.Lock()

    def pick(self, lang: str) -> str:
        """The next greeting for ``lang`` (en or es, anything else reads as en), never the one before it."""
        code = lang if lang in GREETINGS else "en"
        pool = GREETINGS[code]
        with self._lock:
            last = self._last.get(code)
            index = 0 if last not in pool else (pool.index(last) + 1) % len(pool)
            self._last[code] = pool[index]
            return pool[index]

    def on_event(self, kind: str, extra: Mapping) -> None:
        if kind != EVENT:
            return
        if self._silenced():
            return
        lang = extra.get("lang") if isinstance(extra, Mapping) else None
        text = self.pick(lang if isinstance(lang, str) else "en")
        if self._background:
            threading.Thread(target=self.deliver, args=(text,), name="stackchan-hello", daemon=True).start()
        else:
            self.deliver(text)

    def deliver(self, text: str) -> bool:
        """Say ``text``; try again while the robot is busy, for RETRY_FOR_S seconds."""
        until = self._clock() + RETRY_FOR_S
        while True:
            try:
                if self._say(text):
                    return True
            except Exception:
                logger.warning("the greeting could not be spoken", exc_info=True)
                return False
            if self._clock() >= until:
                return False
            self._sleep(RETRY_EVERY_S)

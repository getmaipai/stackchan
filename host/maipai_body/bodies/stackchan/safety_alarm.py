"""Home's safety alarm on a StackChan: the shared controller with this body's seams.

The rule is commons `maipai_bot_host.initiative.alarm.AlarmController` (chime, the
recorded alarm line, the volume floor, the look, one acknowledgement). This module
only supplies what a StackChan is made of:

* the chime is the unit's own `needs_you` sound, asked as urgent so it plays at night;
* the alarm line is a clip from Home's verified clip bundle, said on every connected
  unit through `StackChanTurnBridge.say_clips` at the safety priority;
* the look is the ring's one amber row (the `alarm` light fact) and the head facing front;
* the volume is the unit's own level.

Who is near is not known here. Home's `child_present` note says a child is near for a
while and never says no child is near, so every unit counts as unknown and the shared
rule adds the child line when the bundle has one.
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable, Iterable
from typing import Any

from maipai_bot_host.initiative.alarm import AlarmController
from maipai_bot_host.speech.offline_clips import alarm_child_clip_ids, alarm_clip_ids

logger = logging.getLogger(__name__)

CHIME = "needs_you"


class Player:
    """The alarm's sounds, one after another on a worker so Home's command is answered at once.

    `say_clips` blocks until a line is said. A cleared alarm empties what is still waiting;
    a line already playing finishes (it is a few seconds long)."""

    def __init__(
        self,
        devices: Callable[[], Iterable[str]],
        say_clips: Callable[[str, list[str]], bool],
        chime: Callable[[], Any],
        *,
        start_worker: bool = True,
    ) -> None:
        self._devices = devices
        self._say_clips = say_clips
        self._chime = chime
        self._jobs: queue.Queue[Callable[[], None] | None] = queue.Queue()
        if start_worker:
            threading.Thread(target=self._work, name="stackchan-safety-alarm", daemon=True).start()

    def chime(self) -> None:
        self._jobs.put(self._chime)

    def clips(self, clip_ids: list[str]) -> None:
        ids = list(clip_ids)
        self._jobs.put(lambda: self._say(ids))

    def stop(self) -> None:
        while True:
            try:
                self._jobs.get_nowait()
            except queue.Empty:
                return

    def _say(self, clip_ids: list[str]) -> None:
        for device_id in list(self._devices()):
            if not self._say_clips(device_id, clip_ids):
                logger.warning(
                    "StackChan could not say the alarm line on unit %s; check that the unit is connected and Home's clip bundle is installed",
                    device_id,
                )

    def run_pending(self) -> None:
        """Run what is waiting, in order (the worker's body, and a test's way to run it inline)."""
        while True:
            try:
                job = self._jobs.get_nowait()
            except queue.Empty:
                return
            if job is not None:
                self._run(job)

    def _run(self, job: Callable[[], None]) -> None:
        try:
            job()
        except Exception:
            logger.warning("a StackChan alarm sound failed; the alarm keeps repeating", exc_info=True)

    def close(self) -> None:
        """The service is stopping: drop what is waiting and end the worker thread."""
        self.stop()
        self._jobs.put(None)

    def _work(self) -> None:
        while True:
            job = self._jobs.get()
            if job is None:
                return
            self._run(job)


class Volume:
    def __init__(self, get_level: Callable[[], int], set_level: Callable[[int], Any]) -> None:
        self._get, self._set = get_level, set_level

    def get_level(self) -> int:
        return int(self._get())

    def set_level(self, level: int) -> None:
        self._set(int(level))


def presenter(light_update: Callable[..., Any], face_front: Callable[[], Any]) -> Callable[[bool], None]:
    """The ring's amber row while the alarm is on, and the head facing front once when it starts.

    A head that may not move (emergency stop, fallen, full quiet) keeps the ring and skips the pose."""

    def show(active: bool) -> None:
        light_update(alarm=bool(active))
        if not active:
            return
        try:
            face_front()
        except Exception:
            logger.warning("the StackChan alarm pose was skipped; the alarm still sounds", exc_info=True)

    return show


def build(
    *,
    bundle: Callable[[], Any],
    devices: Callable[[], Iterable[str]],
    say_clips: Callable[[str, list[str]], bool],
    chime: Callable[[], Any],
    send: Callable[[dict], bool],
    get_volume: Callable[[], int],
    set_volume: Callable[[int], Any],
    present: Callable[[bool], None],
    player: Player | None = None,
    **kw: Any,
) -> AlarmController:
    """The shared controller. `bundle()` gives Home's clip bundle, or raises when it is not installed
    (then the chime still plays and no line is named)."""

    def lines() -> tuple[Any, Callable[[str], bool]] | None:
        try:
            found = bundle()
        except Exception:
            logger.warning("Home's clip bundle is not installed, so the alarm plays its chime with no spoken line", exc_info=True)
            return None
        return found.manifest, found.has

    def resolve(kind: str | None, area: str | None) -> list[str]:
        got = lines()
        return alarm_clip_ids(got[0], got[1], kind, area) if got else []

    def child() -> list[str]:
        got = lines()
        return alarm_child_clip_ids(got[1]) if got else []

    return AlarmController(
        player=player or Player(devices, say_clips, chime),
        present=present,
        resolve_clips=resolve,
        child_clips=child,
        send_action=send,
        audience=lambda: [{"device_id": device_id} for device_id in devices()] or [{}],
        is_child=lambda _entry: True,
        evidence=lambda: {},
        volume=Volume(get_volume, set_volume),
        **kw,
    )


def handler(controller: AlarmController) -> Callable[[dict], dict]:
    """Home's `alarm` device command. A bad command is refused with the reason, never raised into the channel."""

    def handle(payload: dict) -> dict:
        try:
            controller.handle_command(payload if isinstance(payload, dict) else {})
        except ValueError as exc:
            return {"result": f"refused:{exc}"}
        return {"result": "ok"}

    return handle

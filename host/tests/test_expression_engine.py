"""EXPR-01: the real motion worker and the fake client under the shared engine (the cue rules are tested in commons)."""

from __future__ import annotations

import threading
import time

from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient
from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE
from maipai_bot_host.expression.engine import ExpressionEngine
from maipai_bot_host.cue import Cue, Phase
from maipai_bot_host.expression.scripted_source import scripted_bench_sequence
from maipai_bot_host.expression.suppression import SuppressionContext


class _SlowSetTargetClient(FakeReachyMiniClient):
    """Hold a worker write in flight while a stop arrives on another thread."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()
        self.windows: list[tuple[float, float]] = []

    def set_target(self, *args, **kwargs):  # type: ignore[override]
        start = time.monotonic()
        self.started.set()
        self.release.wait(timeout=5)
        super().set_target(*args, **kwargs)
        self.windows.append((start, time.monotonic()))


def test_the_scripted_bench_sequence_renders_every_mapped_primitive():
    client = FakeReachyMiniClient()
    engine = ExpressionEngine(client, REACHY_MINI_PROFILE)
    context = SuppressionContext()

    rendered_primitives = set()
    for cue in scripted_bench_sequence():
        outcome = engine.handle(cue, context)
        if outcome.rendered:
            rendered_primitives.add(outcome.primitive)

    assert rendered_primitives == {
        "listen",
        "glance",
        "tilt",
        "nod",
        "perk",
        "attend",
        "speak",
        "settle",
    }


def test_a_cues_own_target_direction_reaches_the_renderer():
    """A glance's target_direction_rad, not the runtime doa_angle_rad, decides its side."""
    client = FakeReachyMiniClient()
    engine = ExpressionEngine(client, REACHY_MINI_PROFILE)
    cue = Cue(phase=Phase.SIGNAL, cue_seq=0, has_target=True, target_direction_rad=-0.5)

    engine.handle(cue, SuppressionContext(), doa_angle_rad=0.9)

    first = client.sent_commands[0]
    assert first.pose.yaw < 0, "the cue's own left-side target was ignored"


def test_stop_preempts_a_motion_write_in_flight_on_the_worker_thread():
    client = _SlowSetTargetClient()
    engine = ExpressionEngine(client, REACHY_MINI_PROFILE, threaded=True)
    engine.handle(Cue(phase=Phase.HEARD, cue_seq=0), SuppressionContext())
    assert client.started.wait(timeout=2), "the worker never started its target write"

    stop_start = time.monotonic()
    engine.handle(Cue(phase=Phase.CANCEL, cue_seq=1), SuppressionContext())
    stop_returned_at = time.monotonic()

    client.release.set()
    engine.close()
    assert stop_returned_at - stop_start < 0.1
    assert any(c.kind == "hold" for c in client.sent_commands)


def test_one_motion_worker_serializes_targets_from_concurrent_callers():
    client = _SlowSetTargetClient()
    client.release.set()
    engine = ExpressionEngine(client, REACHY_MINI_PROFILE, threaded=True)
    listen_cue = Cue(phase=Phase.HEARD, cue_seq=0)
    nod_cue = Cue(phase=Phase.OUTCOME, cue_seq=1, outcome_ok=True)
    threads = [
        threading.Thread(target=engine.handle, args=(listen_cue, SuppressionContext())),
        threading.Thread(target=engine.handle, args=(nod_cue, SuppressionContext())),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
    time.sleep(0.1)
    engine.close()

    ordered = sorted(client.windows)
    for (_, end), (next_start, _) in zip(ordered, ordered[1:]):
        assert end <= next_start, "two target writes overlapped"


def test_a_direction_free_cue_falls_back_to_the_live_direction_of_arrival():
    client = FakeReachyMiniClient()
    engine = ExpressionEngine(client, REACHY_MINI_PROFILE)
    cue = Cue(phase=Phase.HEARD, cue_seq=0)

    engine.handle(cue, SuppressionContext(), doa_angle_rad=-0.7)

    first = client.sent_commands[0]
    assert first.pose.yaw < 0, "listen did not orient toward the live direction of arrival"


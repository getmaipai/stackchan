"""HUM-96: StackChan turns to a person facing it and nods once, only with robot.gaze_interest on."""

import random

from maipai_bot_host.vision.landmarks import FiveLandmarks

from maipai_body.bodies.stackchan.look_back import LookBack


def frontal(dx=0.0):
    return FiveLandmarks(
        bbox=(120 + dx, 70, 80, 100),
        right_eye=(140 + dx, 100),
        left_eye=(180 + dx, 100),
        nose=(160 + dx, 122),
        right_mouth=(145 + dx, 141),
        left_mouth=(175 + dx, 141),
    )


def build(*, on=True, blocked=False):
    now = [0.0]
    back = LookBack(
        enabled=lambda: on,
        blocked=lambda: blocked,
        clock=lambda: now[0],
        rng=random.Random(1),
    )
    return back, now


def watch(back, now, faces, seconds, step=0.5):
    out, nods = [], 0
    for _ in range(int(seconds / step)):
        now[0] += step
        out.append(back.see(faces, 320, 240))
        nods += bool(back.take_nod())
    return out, nods


def test_a_held_face_look_aims_at_that_face_and_nods_once():
    back, now = build()
    out, nods = watch(back, now, [frontal(), frontal(dx=60)], 4.0)
    assert nods == 1
    aims = [o for o in out if o is not None]
    assert aims and abs(aims[-1][0] - (120 + 40) / 320) < 0.3


def test_off_means_nothing():
    back, now = build(on=False)
    out, nods = watch(back, now, [frontal()], 4.0)
    assert nods == 0 and all(o is None for o in out)


def test_blocked_means_no_nod():
    back, now = build(blocked=True)
    _, nods = watch(back, now, [frontal()], 4.0)
    assert nods == 0


def test_it_glances_aside_after_a_while():
    back, now = build()
    out, _ = watch(back, now, [frontal()], 20.0)
    xs = {round(o[0], 2) for o in out if o is not None}
    assert len(xs) > 1


def test_leaving_and_returning_needs_a_new_sustained_look():
    back, now = build()
    watch(back, now, [frontal()], 3.0)
    watch(back, now, [], 3.0)
    now[0] += 0.5
    assert back.see([frontal()], 320, 240) is None

"""WAKE-FIRST: StackChan never speaks asleep. A sleeping body wakes first, confirms it is awake, then says the line;
a wake that does not take refuses with wake_failed; the answer to Home is `result`: said or refused:<reason>."""

from __future__ import annotations

from maipai_body.bodies.stackchan.announce import Announcer


def make(asleep=True, wakes=True, night=False, in_view=None):
    log: list[str] = []
    state = {"asleep": asleep, "now": 0.0, "busy": False}

    def wake() -> None:
        log.append("wake")
        if wakes:
            state["asleep"] = False

    def say(text: str) -> bool:
        log.append("say-asleep" if state["asleep"] else "say")
        return not state["busy"]

    def sleep(seconds: float) -> None:  # the wait for the answer: time passes and the timers loop ticks
        state["now"] += seconds
        announcer.tick()

    announcer = Announcer(
        show=lambda text: log.append("card"),
        say=say,
        night=lambda: night,
        clock=lambda: state["now"],
        asleep=lambda: state["asleep"],
        wake=wake,
        in_view=lambda: in_view,
        sleep=sleep,
    )
    return announcer, log, state


def test_a_sleeping_body_wakes_before_it_says_the_line():
    announcer, log, _ = make()
    answer = announcer.handle_and_wait({"text": "Flood warning", "urgent": True})
    assert answer["result"] == "said"
    assert log.index("wake") < log.index("say") and "say-asleep" not in log


def test_a_body_that_cannot_wake_does_not_speak_and_says_why():
    announcer, log, _ = make(wakes=False)
    answer = announcer.handle_and_wait({"text": "Flood warning"})
    assert answer["result"] == "refused:wake_failed"
    assert not any(entry.startswith("say") for entry in log)


def test_an_awake_body_just_speaks_and_reports_heard_when_it_can_tell():
    announcer, log, _ = make(asleep=False, in_view=True)
    answer = announcer.handle_and_wait({"text": "Dinner is ready"})
    assert answer == {"status": "delivered", "result": "said", "heard_by_someone": True}


def test_refusals_carry_a_reason_code():
    announcer, _, _ = make(asleep=False, night=True)
    assert announcer.handle_and_wait({"text": "x"})["result"] == "refused:quiet_hours"
    announcer.muted = True
    announcer.night = lambda: False  # noqa: not used by refusal order; muted comes first anyway
    assert announcer.handle_and_wait({"text": "x"})["result"] == "refused:muted"
    announcer.enabled = False
    assert announcer.handle_and_wait({"text": "x"})["result"] == "refused:disabled"
    assert announcer.handle_and_wait({"text": " "})["result"] == "refused:empty"


def test_a_busy_body_that_never_frees_up_refuses_busy():
    announcer, _, state = make(asleep=False)
    state["busy"] = True
    assert announcer.handle_and_wait({"text": "x"})["result"] == "refused:busy"


def test_a_carried_or_fallen_sleeping_body_speaks_but_is_never_woken_or_moved():
    log: list[str] = []
    state = {"now": 0.0}

    def sleep(seconds: float) -> None:
        state["now"] += seconds
        announcer.tick()

    announcer = Announcer(
        show=lambda text: None,
        say=lambda text: log.append("say") or True,
        clock=lambda: state["now"],
        asleep=lambda: True,
        wake=lambda: log.append("wake"),
        tucked=lambda: True,
        sleep=sleep,
    )
    answer = announcer.handle_and_wait({"text": "Put me down", "urgent": True})
    assert answer["result"] == "said"
    assert log == ["say"]  # wake (head up) is never commanded


def test_the_shared_speech_gate_wakes_then_speaks_and_refuses_when_the_wake_fails():
    from maipai_body.app import StackChanBehavior

    class Fake:
        def __init__(self, wakes, tucked=False):
            self.asleep, self.wakes, self._tucked, self.log = True, wakes, tucked, []
            self.announce = lambda t: self.log.append("say") or True

        body_asleep = lambda self: self.asleep  # noqa: E731
        speech_tucked = lambda self: self._tucked  # noqa: E731

        def wake_for_speech(self):
            self.log.append("wake")

        def rest_step(self, now):
            if self.wakes:
                self.asleep = False

    ok = Fake(True)
    assert StackChanBehavior.say_awake(ok, "hi") and ok.log == ["wake", "say"]
    bad = Fake(False)
    assert not StackChanBehavior.say_awake(bad, "hi") and bad.log == ["wake"]
    carried = Fake(False, tucked=True)
    assert StackChanBehavior.say_awake(carried, "hi") and carried.log == ["say"]

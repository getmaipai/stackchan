"""A unit that disconnects in the middle of a turn is not a program error: its face update is skipped with one plain line, no traceback."""

import logging

from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_bot_host.hal.errors import BodyLost


def _bridge(sink):
    bridge = object.__new__(StackChanTurnBridge)  # only the sink handler is under test
    bridge.expression_sink = sink
    return bridge


def test_a_unit_that_left_mid_turn_is_one_plain_line_without_a_traceback(caplog):
    def sink(state, mood=None):
        raise BodyLost("StackChan camera stream command failed. Reconnect it and retry.")

    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.turn"):
        _bridge(sink)._run_expression_sink("speaking", None)
    assert [r for r in caplog.records if "disconnected" in r.getMessage()], "the skip is said once"
    assert not [r for r in caplog.records if r.exc_info], "a unit leaving is not logged as a traceback"


def test_a_connection_error_is_treated_the_same(caplog):
    def sink(state, mood=None):
        raise ConnectionError("StackChan 00:87 is not connected.")

    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.turn"):
        _bridge(sink)._run_expression_sink("speaking", None)
    assert not [r for r in caplog.records if r.exc_info]


def test_any_other_failure_still_keeps_its_traceback(caplog):
    def sink(state, mood=None):
        raise ValueError("a real bug")

    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.turn"):
        _bridge(sink)._run_expression_sink("speaking", None)
    assert [r for r in caplog.records if r.exc_info]


def test_a_rest_step_on_a_unit_that_left_is_one_plain_line(caplog):
    from maipai_body.bodies.stackchan import routines

    with caplog.at_level(logging.INFO, logger=routines.LOG.name):
        routines.log_step_failure("head pose set", BodyLost("StackChan did not complete head.set. Reconnect it and retry."))
        assert not [r for r in caplog.records if r.exc_info] and "disconnected" in caplog.text
        routines.log_step_failure("head pose set", ValueError("a real bug"))
        assert [r for r in caplog.records if r.exc_info]


def test_a_light_poll_on_a_unit_that_left_is_one_plain_line(caplog):
    import threading

    from maipai_body.bodies.stackchan import light_wiring

    class Stop(threading.Event):
        def wait(self, timeout=None):
            return True  # one pass

    for error, wants_traceback in ((BodyLost("StackChan did not complete self.battery.get_status. Reconnect it and retry."), False), (ValueError("a real bug"), True)):
        caplog.clear()

        class Poller:
            def poll(self, error=error):
                raise error

        with caplog.at_level(logging.INFO, logger=light_wiring.logger.name):
            light_wiring.run_poll_loop(Poller(), Stop())
        assert bool([r for r in caplog.records if r.exc_info]) is wants_traceback

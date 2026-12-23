"""HUM-35: a thinking pause makes StackChan nod, rarely, and never on a client that cannot report pauses."""
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge


class Loop:
    def call_soon_threadsafe(self, fn):
        fn()


class Bridge:
    def __init__(self):
        self.now, self.nods = 0.0, 0
        self.nod = self._nod

    def _clock(self):
        return self.now

    def _nod(self):
        self.nods += 1


def holds(bridge, times):
    on_hold = StackChanTurnBridge.nod_on_hold(bridge, Loop())
    for t in times:
        bridge.now = t
        on_hold()
    return bridge.nods


def test_one_nod_then_a_gap():
    assert holds(Bridge(), [10.0, 12.0]) == 1
    assert holds(Bridge(), [10.0, 14.0]) == 2


def test_at_most_three_per_utterance():
    assert holds(Bridge(), [10.0, 15.0, 20.0, 25.0]) == 3


def test_on_hold_is_passed_only_to_a_client_that_takes_it():
    class Old:
        def run(self, capture):
            pass

    class New:
        def run(self, capture, on_hold=None):
            pass

    assert StackChanTurnBridge._early_kwargs(Old(), None, None, print) == {}
    assert StackChanTurnBridge._early_kwargs(New(), None, None, print) == {"on_hold": print}

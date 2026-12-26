"""The brain-lost, brain-back and retry lines follow the shared ClipRules; StackChan plays Home's recorded lines for them."""

from __future__ import annotations

from maipai_body.bodies.stackchan.clip_watch import CLASS_OF, ClipWatch


class _State:
    def __init__(self):
        self.now = 100.0
        self.connected = True
        self.speech_at = None
        self.user_at = None
        self.audio_at = None


def _watch():
    state, said = _State(), []
    watch = ClipWatch(
        clock=lambda: state.now,
        read=lambda: dict(
            app_running=True, connected=state.connected, speech_at=state.speech_at, user_at=state.user_at, audio_at=state.audio_at
        ),
        say=lambda cls, look: said.append((cls, look)) or True,
    )
    return watch, state, said


def test_a_lost_link_says_the_unreachable_line_once_after_the_grace_and_the_return_says_reconnect():
    watch, state, said = _watch()
    watch.tick()  # first sight, connected
    state.connected = False
    watch.tick()
    assert said == []  # inside the grace
    state.now += 2.5
    watch.tick()
    assert said == [("unreachable", "STARTLE")]
    state.now += 5
    watch.tick()
    assert said == [("unreachable", "STARTLE")]  # once per outage
    state.connected = True
    state.now += 5
    watch.tick()
    assert said[-1] == ("reconnect", "ACK")


def test_an_unanswered_turn_is_not_a_canned_clip_here():
    """error.generic has no recording class on StackChan (its own no-answer feedback covers it): it is skipped, not said."""
    assert "error.generic" not in CLASS_OF


def test_a_refused_line_is_not_retried_every_tick():
    watch, state, said = _watch()
    watch._say = lambda cls, look: False
    watch.tick()
    state.connected = False
    watch.tick()
    state.now += 2.5
    watch.tick()
    watch.tick()  # the rules already counted it said; one try only
    assert said == []

"""A spoken dance ask: the eyes dance at once, the head bob comes in after them once the turn is over (ML02: no motion while listening)."""

from test_stackchan_dance import World

from maipai_body.bodies.stackchan.dance import HEAD_AFTER_EYES_S


def test_eyes_start_at_once_and_the_head_follows_the_turn_end():
    world = World(awake=True, in_turn=True)
    runner = world.build()
    world.start = world.t
    world.at(2.0, lambda: world.set(in_turn=False))  # the turn (reply and follow-up listen) ends two seconds in
    runner.request("voice")
    faces = world.names("face")
    dances = world.names("dance")
    assert faces and faces[0][0] == 0.0 and faces[0][1] == ("happy",), "the eyes must not wait for the turn"
    assert dances, "the head dance must start"
    assert dances[0][0] >= 2.0 + HEAD_AFTER_EYES_S - 0.3, "no head motion while the turn is open (ML02)"


def test_head_bob_comes_after_the_eyes_when_no_turn_is_open():
    world = World(awake=True, in_turn=False)
    runner = world.build()
    world.start = world.t
    runner.request("voice")
    play_face = [t for t, _ in world.names("face")]
    head = [t for t, _ in world.names("dance")]
    assert play_face[0] == 0.0 and head[0] >= HEAD_AFTER_EYES_S - 0.01

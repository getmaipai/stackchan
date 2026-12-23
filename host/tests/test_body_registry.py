from maipai_bot_host.bodies.registry import selected

from maipai_body.bodies.table import BODIES


def test_this_bots_table_selects_its_bodies():
    assert selected({}).id == "reachy_mini"
    assert selected({"MAIPAI_BODY": "something-else"}).id == "reachy_mini"
    for word in ("stackchan", "STACKCHAN", " fake "):
        entry = selected({"MAIPAI_BODY": word})
        assert entry.id == "stackchan" and entry.hosted
    words = [w for entry in BODIES for w in entry.words]
    assert len(words) == len(set(words))

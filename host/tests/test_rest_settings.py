"""The robot stays awake much longer (owner, 2026-11-25): drowsy after 10 minutes, asleep after 30 by day; 1 and 2.5 minutes at night; settings keys robot.rest.*."""
from maipai_body.expression.rest import RestPolicy
from maipai_bot_host.settings_keys import (
    REST_ASLEEP_KEY,
    REST_DROWSY_KEY,
    REST_NIGHT_ASLEEP_KEY,
    REST_NIGHT_DROWSY_KEY,
    rest_thresholds,
)


def test_the_defaults_are_ten_and_thirty_minutes_by_day_and_one_and_two_and_a_half_at_night():
    assert rest_thresholds({}, night=False) == (600.0, 1800.0)
    assert rest_thresholds({}, night=True) == (60.0, 150.0)
    assert rest_thresholds(None, night=False) == (600.0, 1800.0)


def test_the_keys_are_read_and_bad_values_fall_back():
    values = {REST_DROWSY_KEY: 900, REST_ASLEEP_KEY: 3600, REST_NIGHT_DROWSY_KEY: 120, REST_NIGHT_ASLEEP_KEY: 300}
    assert rest_thresholds(values, night=False) == (900.0, 3600.0)
    assert rest_thresholds(values, night=True) == (120.0, 300.0)
    assert rest_thresholds({REST_DROWSY_KEY: "soon", REST_ASLEEP_KEY: True}, night=False) == (600.0, 1800.0)
    assert rest_thresholds({REST_DROWSY_KEY: 1}, night=False)[0] == 30.0          # never under 30 s
    drowsy, asleep = rest_thresholds({REST_DROWSY_KEY: 900, REST_ASLEEP_KEY: 100}, night=False)
    assert asleep >= drowsy + 30                                                # asleep never comes before drowsy


def policy(values: dict, night=lambda: False) -> RestPolicy:
    return RestPolicy(0.0, quiet_hours_active=night, thresholds=lambda n: rest_thresholds(values, n))


def stage(p: RestPolicy, now: float, person: bool = False, turn: bool = False) -> str:
    return p.update(now, person_present=person, turn_active=turn).stage


def test_awake_for_nine_minutes_drowsy_at_ten_asleep_at_thirty():
    p = policy({})
    assert stage(p, 540) == "awake"
    assert stage(p, 599) == "awake"
    assert stage(p, 600) == "drowsy"
    assert stage(p, 1799) == "drowsy"
    assert stage(p, 1800) == "asleep"


def test_at_night_it_sleeps_early():
    p = policy({}, night=lambda: True)
    assert stage(p, 59) == "awake"
    assert stage(p, 60) == "drowsy"
    assert stage(p, 150) == "asleep"


def test_a_person_in_view_keeps_it_awake_and_waking_is_instant():
    p = policy({})
    for t in range(0, 4000, 20):
        assert stage(p, float(t), person=True) == "awake"          # somebody is there the whole hour: never drowsy
    p = policy({})
    assert stage(p, 2000) == "asleep"
    out = p.update(2001.0, person_present=False, turn_active=True)   # a touch, the wake word or a turn
    assert out.stage == "awake" and out.wake_transition
    assert stage(p, 2001 + 599) == "awake"                           # and the count started over


def test_the_old_two_and_five_minutes_are_gone_from_the_app():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "maipai_body" / "app.py").read_text()
    assert "drowsy_after_s=120.0" not in text and "asleep_after_s=300.0" not in text
    assert "thresholds=lambda: (120, 300)" not in text

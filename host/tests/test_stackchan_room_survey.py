# ruff: noqa: E501
# Placement: host (this robot's head and camera, Home's survey routes)
"""The room survey on StackChan: after a set down the robot looks around and sends Home one picture per look over Home's real routes."""

from __future__ import annotations

import http.server
import json
import random
import threading
from urllib.parse import parse_qs, urlparse

import pytest
from maipai_bot_host.presence import room_survey

from maipai_body.bodies.stackchan.room_survey_run import RoomSurveyRun


@pytest.fixture
def home():
    """A stand-in Home with the two survey routes over a real socket."""
    got: dict = {"frames": [], "finished": [], "cookies": set(), "frame_status": 200}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            url = urlparse(self.path)
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            got["cookies"].add(self.headers.get("Cookie"))
            parts = url.path.strip("/").split("/")  # api devices me survey <id> frame|finish
            status, reply = 404, {}
            if parts[:4] == ["api", "devices", "me", "survey"] and parts[-1] == "frame":
                query = parse_qs(url.query)
                got["frames"].append((parts[4], float(query["yaw"][0]), float(query["pitch"][0]), body))
                status, reply = got["frame_status"], {"recognized": False}
            elif parts[:4] == ["api", "devices", "me", "survey"] and parts[-1] == "finish":
                got["finished"].append(parts[4])
                status, reply = 200, {"verdict": "new", "place_name": "kitchen"}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", got
    server.shutdown()
    server.server_close()


class Body:
    """Stands in for the behavior's callbacks."""

    def __init__(self, base=""):
        self.now, self.held, self.block, self.base = 0.0, False, "", base
        self.moves, self.pending, self.pose = [], [], (4.0, 2.0)

    def move(self, yaw_left, pitch):
        self.moves.append((yaw_left, pitch))

    def run(self, **over):
        kwargs = dict(
            held=lambda: self.held,
            blocked=lambda: self.block,
            move=self.move,
            grab=lambda: b"jpeg",
            credentials=lambda: ("abc", self.base),
            pose_deg=lambda: self.pose,
            limit_deg=60.0,
            clock=lambda: self.now,
            spawn=self.pending.append,
            sleep=lambda s: None,
            rng=random.Random(3),
        )
        kwargs.update(over)
        return RoomSurveyRun(**kwargs)

    def carry_and_set_down(self, survey):
        self.held = True
        survey.tick()
        self.held = False
        self.now += 1.0
        survey.tick()  # the moment it was put down


def test_nothing_happens_to_a_robot_that_was_never_picked_up() -> None:
    body = Body("http://192.0.2.1")
    survey = body.run()
    for _ in range(100):
        body.now += 5.0
        assert survey.tick() is False
    assert body.pending == [] and body.moves == []


def test_a_set_down_starts_one_survey_only_after_it_settled_and_stayed_quiet() -> None:
    body = Body("http://192.0.2.1")
    survey = body.run()
    body.carry_and_set_down(survey)
    body.now += 5.0
    assert survey.tick() is False  # not settled yet
    body.now += 10.0
    body.block = "a turn is running"
    assert survey.tick() is False
    body.block = ""
    assert survey.tick() is False  # free again, but the quiet time starts over
    body.now += 25.0
    assert survey.tick() is True and survey.running and len(body.pending) == 1
    assert survey.tick() is False  # one at a time


def test_the_looks_reach_homes_routes_signed_in_and_the_head_goes_back(home) -> None:
    base, got = home
    body = Body(base)
    survey = body.run()
    body.carry_and_set_down(survey)
    body.now += 40.0
    assert survey.tick() is True
    body.pending.pop()()  # the survey thread's work, run here
    plan = room_survey.glance_plan(random.Random(3), limit_deg=60.0)
    assert not survey.running and survey.results[-1]["stopped"] is None and survey.results[-1]["name"] == "kitchen"
    assert len(got["frames"]) == survey.results[-1]["sent"] > 0 and got["cookies"] == {"session=abc"}
    ids = {sid for sid, _yaw, _pitch, _body in got["frames"]}
    assert len(ids) == 1 and got["finished"] == list(ids)
    assert all(abs(yaw) <= 60.0 and picture == b"jpeg" for _sid, yaw, _pitch, picture in got["frames"])
    assert len(plan) >= 4  # the id draw comes first, so the plan here differs; the limit is what is checked above
    assert body.moves[-1] == (-4.0, 2.0)  # back to where the head was
    body.now += 500.0
    assert survey.tick() is False  # done: not repeated until the next carry


def test_a_lift_during_the_survey_stops_it_and_it_runs_again_after_the_next_set_down(home) -> None:
    base, got = home
    body = Body(base)
    looks = []

    def grab():
        looks.append(1)
        if len(looks) == 2:
            body.held = True  # picked up while it looks
        return b"jpeg"

    survey = body.run(grab=grab)
    body.carry_and_set_down(survey)
    body.now += 40.0
    assert survey.tick() is True
    body.pending.pop()()
    assert survey.results[-1]["stopped"] == "lifted" and got["finished"] == []
    assert body.moves[-1] != (-4.0, 2.0)  # a held robot is not moved back
    assert survey.trigger.pending


def test_an_unpaired_robot_or_a_home_without_place_memory_asks_nothing_more(home) -> None:
    base, got = home
    body = Body("")
    survey = body.run()
    body.carry_and_set_down(survey)
    body.now += 40.0
    survey.tick()
    body.now += 40.0
    assert survey.tick() is False and body.pending == []
    body.base = base
    got["frame_status"] = 404
    assert survey.tick() is True
    body.pending.pop()()
    assert survey.results[-1]["stopped"] == "unsupported" and len(got["frames"]) == 1
    body.carry_and_set_down(survey)
    body.now += 500.0
    survey.tick()
    body.now += 500.0
    assert survey.tick() is False  # this Home has no place memory: never asked again


def test_the_service_ticks_the_survey_and_moves_through_the_head_gate() -> None:
    import inspect

    from maipai_body import app

    source = inspect.getsource(app)
    assert "behavior.room_survey = RoomSurveyRun(" in inspect.getsource(app._start_robot_checkin)
    assert "survey.tick()" in source
    assert "self.shared_look_turn(yaw_deg, pitch_deg, seconds)" in inspect.getsource(app.StackChanBehavior.room_survey_move)
    assert "privacy.vision_off" in inspect.getsource(app.StackChanBehavior.room_survey_block)

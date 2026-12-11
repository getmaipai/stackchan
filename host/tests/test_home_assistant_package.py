"""The Home Assistant package: spoken requests by trigger phrase, one listed camera picture, token from the environment only."""

import pytest

from maipai_packages.home_assistant import HomeAssistant, HomeAssistantError

JPEG = b"\xff\xd8\xff" + b"x" * 100


class Resp:
    def __init__(self, status=200, payload=None, content=b""):
        self.status_code, self._payload, self.content = status, payload, content

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError("bad")

    def iter_content(self, size):
        for start in range(0, len(self.content), size):
            yield self.content[start : start + size]

    def json(self):
        return self._payload


class Session:
    def __init__(self, post=None, get=None):
        self.posts, self.gets, self._post, self._get = [], [], post, get

    def post(self, url, **kw):
        self.posts.append((url, kw))
        return self._post(url, kw)

    def get(self, url, **kw):
        self.gets.append((url, kw))
        return self._get(url, kw)


def _speech(text):
    return Resp(payload={"response": {"speech": {"plain": {"speech": text}}}})


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setenv("STACKCHAN_HA_TOKEN", "test-token-value")


def _ha(**kw):
    kw.setdefault("allow_plain_http", True)
    kw.setdefault("allow_unidentified", True)
    return HomeAssistant("http://192.0.2.20:8123", cameras={"front door": "camera.front_door"}, **kw)


def test_only_requests_with_the_trigger_phrase_go_to_home_assistant():
    session = Session(post=lambda u, k: _speech("Turned off the kitchen light."))
    ha = _ha(session=session)
    assert ha.handle("what is the capital of France") is None and not session.posts
    assert ha.handle("Home Assistant, turn off the kitchen light") == "Turned off the kitchen light."
    url, kw = session.posts[0]
    assert url == "http://192.0.2.20:8123/api/conversation/process"
    assert kw["json"]["text"] == "turn off the kitchen light"
    assert kw["headers"]["Authorization"] == "Bearer test-token-value"


def test_the_trigger_alone_asks_what_to_do():
    assert _ha(session=Session()).handle("home assistant") == "What should I ask Home Assistant?"


def test_a_missing_token_says_how_to_fix_it(monkeypatch):
    monkeypatch.delenv("STACKCHAN_HA_TOKEN")
    reply = _ha(session=Session(post=lambda u, k: _speech("x"))).handle("home assistant turn on the lamp")
    assert "STACKCHAN_HA_TOKEN" in reply


def test_an_unreachable_server_is_a_plain_message():
    import requests

    def boom(u, k):
        raise requests.ConnectionError("down")

    assert "could not reach Home Assistant" in _ha(session=Session(post=boom)).handle("home assistant lights off")


def test_a_listed_camera_picture_goes_to_the_model_once_and_stays_local():
    asked = []
    session = Session(get=lambda u, k: Resp(content=JPEG))
    ha = _ha(session=session, ask_model=lambda q, jpeg: asked.append((q, jpeg)) or "A package is on the step.")
    assert ha.handle("home assistant what do you see on the front door camera") == "A package is on the step."
    assert session.gets[0][0] == "http://192.0.2.20:8123/api/camera_proxy/camera.front_door"
    assert asked[0][1] == JPEG


def test_a_camera_that_is_not_listed_cannot_be_fetched():
    with pytest.raises(HomeAssistantError, match="not on the list"):
        _ha(session=Session()).snapshot("camera.bedroom")


def test_a_bad_picture_is_refused():
    ha = _ha(session=Session(get=lambda u, k: Resp(content=b"<html>")))
    with pytest.raises(HomeAssistantError, match="usable picture"):
        ha.snapshot("camera.front_door")


def test_the_address_must_be_http():
    with pytest.raises(HomeAssistantError, match="http://"):
        HomeAssistant("ftp://x")


def test_it_is_off_by_default_and_switches_on_from_robot_toml():
    from maipai_body.config import RobotConfig, build_brain

    assert RobotConfig().packages.home_assistant.enabled is False and [h for h in build_brain(RobotConfig()).handlers if type(h).__name__ not in ("LocalTools", "WebSearchGate", "ChatMemoryGate")] == []
    cfg = RobotConfig.model_validate({"packages": {"home_assistant": {"enabled": True, "url": "https://ha.example.com"}}})
    assert len([h for h in build_brain(cfg).handlers if type(h).__name__ not in ("LocalTools", "WebSearchGate", "ChatMemoryGate")]) == 1


# ---- over real HTTP against a fake Home Assistant and a fake picture-reading model -------------------------

def _serve(handler_class):
    import threading
    from http.server import ThreadingHTTPServer

    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_the_whole_camera_path_runs_over_http_and_the_picture_stays_local(monkeypatch):
    import base64
    import json
    from http.server import BaseHTTPRequestHandler

    seen = {"ha_auth": [], "model_body": None, "ha_paths": []}

    class FakeHA(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            seen["ha_paths"].append(self.path)
            seen["ha_auth"].append(self.headers.get("Authorization"))
            if self.path == "/api/camera_proxy/camera.front_door":
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(JPEG)))
                self.end_headers()
                self.wfile.write(JPEG)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            seen["ha_paths"].append(self.path)
            seen["ha_auth"].append(self.headers.get("Authorization"))
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            reply = json.dumps({"response": {"speech": {"plain": {"speech": f"Done: {body['text']}"}}}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

    class FakeModel(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen["model_body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            reply = json.dumps({"choices": [{"message": {"content": "A parcel on the step."}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

    ha_server, model_server = _serve(FakeHA), _serve(FakeModel)
    try:
        from maipai_packages.home_assistant.client import image_question

        ha = HomeAssistant(
            f"http://127.0.0.1:{ha_server.server_port}",
            allow_unidentified=True,
            cameras={"front door": "camera.front_door"},
            ask_model=image_question(f"http://127.0.0.1:{model_server.server_port}/v1", "m", None),
        )
        assert ha.handle("Home Assistant, turn off the porch light") == "Done: turn off the porch light"
        assert ha.handle("home assistant what do you see on the front door camera") == "A parcel on the step."
        assert ha.handle("home assistant show me the garage camera").startswith("Done:")  # not listed: goes to HA as text, no picture fetched
    finally:
        ha_server.shutdown()
        model_server.shutdown()
    assert set(seen["ha_auth"]) == {"Bearer test-token-value"}
    assert "/api/camera_proxy/camera.garage" not in seen["ha_paths"]
    content = seen["model_body"]["messages"][0]["content"]
    image = next(part for part in content if part["type"] == "image_url")["image_url"]["url"]
    assert base64.b64decode(image.split(",", 1)[1]) == JPEG
    assert "test-token-value" not in json.dumps(seen["model_body"])  # the Home Assistant token never reaches the model


# ---- review fixes: reply scrubbing, plain http, who may use it ------------------------------------------------

def test_a_reply_cannot_carry_reply_tags_or_hidden_text_into_speech():
    session = Session(post=lambda u, k: _speech("Done [sound:alarm][scene party] <b>ok</b>‮​"))
    reply = _ha(session=session).handle("home assistant lights on")
    assert "[" not in reply and "]" not in reply and "‮" not in reply and "​" not in reply


def test_a_plain_http_address_with_a_token_needs_an_explicit_opt_in_unless_it_is_this_computer():
    with pytest.raises(HomeAssistantError, match="https"):
        HomeAssistant("http://192.0.2.20:8123")
    HomeAssistant("http://192.0.2.20:8123", allow_plain_http=True)
    HomeAssistant("http://127.0.0.1:8123")
    HomeAssistant("https://ha.example.com")


def test_an_unidentified_speaker_cannot_use_it_unless_the_owner_allowed_that():
    session = Session(post=lambda u, k: _speech("ok"))
    strict = _ha(session=session, allow_unidentified=False)
    assert strict.handle("home assistant lights on") == "I only do that for a person I know. Ask the owner to turn on Home Assistant for everyone."
    assert not session.posts
    open_ha = _ha(session=session, allow_unidentified=True)
    assert open_ha.handle("home assistant lights on") == "ok"


def test_only_listed_adults_can_use_it_and_never_while_a_child_is_near():
    session = Session(post=lambda u, k: _speech("ok"))
    near = [False]
    ha = _ha(session=session, speakers=["alex"], child_present=lambda: near[0])
    assert ha.handle("home assistant lights on", "alex") == "ok"
    assert "only do that for" in ha.handle("home assistant lights on", "riley")
    near[0] = True
    assert "child" in ha.handle("home assistant lights on", "alex")
    assert len(session.posts) == 1

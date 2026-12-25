"""A program Home hosts (started with a hub URL) uses the Home brain with no settings-page step."""

import tomllib

from maipai_bot_host.brain_setup.controller import BrainSetup

from maipai_body import units

HUB = "http://127.0.0.1:3000"


def _hosted(monkeypatch, path):
    monkeypatch.setenv("MAIPAI_HUB_HOST", "1")
    monkeypatch.setenv("MAIPAI_HUB_URL", HUB)
    monkeypatch.setattr("maipai_body.config.example_config_path", lambda: path)


def test_hosted_program_with_no_brain_chosen_uses_home(tmp_path, monkeypatch):
    path = tmp_path / "robot.toml"
    _hosted(monkeypatch, path)
    registry = units.registry_from_disk()
    assert registry.base.brain == "home"
    assert registry.base.home.url == HUB
    assert BrainSetup(path, tmp_path / "stack").current()["mode"] == "home"


def test_an_owner_choice_is_kept(tmp_path, monkeypatch):
    path = tmp_path / "robot.toml"
    path.write_text('[llm]\nurl = "http://192.0.2.5:8080/v1"\nmodel = "m"\n')
    _hosted(monkeypatch, path)
    registry = units.registry_from_disk()
    assert registry.base.brain == "llm"
    assert tomllib.loads(path.read_text()).get("brain") is None


def test_a_program_not_hosted_by_home_is_left_alone(tmp_path, monkeypatch):
    path = tmp_path / "robot.toml"
    monkeypatch.delenv("MAIPAI_HUB_HOST", raising=False)
    monkeypatch.setenv("MAIPAI_HUB_URL", HUB)
    monkeypatch.setattr("maipai_body.config.example_config_path", lambda: path)
    units.registry_from_disk()
    assert not path.exists()

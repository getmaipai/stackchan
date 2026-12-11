"""The host update setting and the two update flags, which need this bot's config, example file and cli.

The update channel itself (signed GitHub release, downgrade guard, run_update) is tested in maipai_bot_host."""

from __future__ import annotations

from pathlib import Path

from maipai_bot_host import host_update


def test_update_host_key_is_one_setting_in_the_one_update_section(tmp_path):
    from maipai_body.config import RobotConfig, UpdateConfig, load_config

    assert UpdateConfig().host_key == ""
    assert RobotConfig().update.host_key == ""
    path = tmp_path / "robot.toml"
    path.write_text('[update]\nhost_key = "RWQabc"\n')
    assert load_config(path).update.host_key == "RWQabc"


def test_the_example_config_documents_host_key():
    text = (Path(__file__).resolve().parents[1] / "robot.example.toml").read_text()
    assert "host_key" in text


def test_the_cli_passes_from_and_check_to_the_service_update(monkeypatch):
    import sys

    from maipai_body import cli

    seen: dict[str, object] = {}
    monkeypatch.setattr(host_update, "run_update", lambda source=None, **kw: seen.update(source=source, **kw) or 0)
    monkeypatch.setattr(sys, "argv", ["stackchan", "service", "update", "--check", "--from", "/some/folder"])
    assert cli.main() == 0
    assert seen == {"source": "/some/folder", "check": True, "allow_older": False}


def test_the_cli_passes_allow_older_to_the_service_update(monkeypatch):
    import sys

    from maipai_body import cli

    seen: dict[str, object] = {}
    monkeypatch.setattr(host_update, "run_update", lambda source=None, **kw: seen.update(source=source, **kw) or 0)
    monkeypatch.setattr(sys, "argv", ["stackchan", "service", "update", "--allow-older"])
    assert cli.main() == 0
    assert seen == {"source": None, "check": False, "allow_older": True}

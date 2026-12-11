"""The Stock brain kind: declared on the identity, consent before the first switch to it, and the one-time rewrite of an old route word."""
from __future__ import annotations

import tomllib

import pytest
from maipai_bot_host import brain_kinds, brain_route
from maipai_bot_host.brain_setup.controller import BrainSetup

import maipai_body  # noqa: F401  (configures the identity)
from maipai_body import config as body_config


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(brain_route, "HOSTED_PROVEN", True)
    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\n', encoding="utf-8")
    return BrainSetup(cfg, tmp_path / "stack")


def test_the_identity_declares_stock_with_its_flag():
    stock = brain_kinds.stock_brain()
    assert stock is not None and stock.label == "Stock" and stock.uses_cloud_service is True and stock.needs_account is False
    kind = next(k for k in brain_kinds.kinds() if k["id"] == "stock")
    assert kind["label"] == "Stock" and kind["notice"] and kind["outside_address"] is True
    assert "stock" in brain_kinds.egress_kinds()


def test_switching_without_confirmation_changes_nothing(setup):
    before = setup.config_path.read_text(encoding="utf-8")
    out = setup.apply("stock", {})
    assert out["ok"] is False and out["needs_consent"] is True
    assert out["notice"] == brain_kinds.CLOUD_NOTICE and out["notice_version"] == brain_kinds.NOTICE_VERSION
    assert setup.config_path.read_text(encoding="utf-8") == before
    assert setup.current()["route"] == "custom" and setup.current()["stock_consent"]["required"] is True
    assert setup.apply("stock", {"confirm_notice": "yes"})["ok"] is False  # only the boolean true counts
    assert setup.config_path.read_text(encoding="utf-8") == before


def test_switching_with_confirmation_records_the_consent(setup):
    out = setup.apply("stock", {"confirm_notice": True})
    assert out["ok"] is True
    raw = tomllib.loads(setup.config_path.read_text(encoding="utf-8"))
    assert raw["brain_route"] == "stock"
    assert raw["stock"]["notice_version"] == brain_kinds.NOTICE_VERSION and raw["stock"]["consent_at"].endswith("Z")
    state = setup.current()
    assert state["stock_selected"] is True and state["stock_consent"]["given"] is True and state["stock_consent"]["required"] is False
    assert setup.apply("home", {"url": "http://192.0.2.10:8000"})["ok"]
    assert setup.apply("stock", {})["ok"] is True  # already confirmed for this notice version: no second question


def test_a_new_notice_version_asks_again(setup, monkeypatch):
    assert setup.apply("stock", {"confirm_notice": True})["ok"]
    monkeypatch.setattr(brain_kinds, "NOTICE_VERSION", brain_kinds.NOTICE_VERSION + 1)
    assert brain_kinds.needs_consent(setup.config_path) is True


def test_the_apply_route_answers_the_question_with_200(setup):
    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend.__new__(SettingsBackend)
    backend.brain_setup = setup
    status, body = backend._brain_post("apply", {"mode": "stock"})
    assert status == 200 and body["needs_consent"] is True
    status, body = backend._brain_post("apply", {"mode": "stock", "confirm_notice": True})
    assert status == 200 and body["ok"] is True


OLD = 'brain = "llm"\nbrain_route = "{word}"\n\n[llm]\nurl = "http://192.0.2.10:8080"\n'


@pytest.mark.parametrize("word", ["cloud", "hosted"])
def test_loading_the_config_rewrites_an_old_route_word_once(tmp_path, word):
    cfg = tmp_path / "robot.toml"
    cfg.write_text(OLD.format(word=word), encoding="utf-8")
    assert body_config.load_config(cfg).brain_route == "stock"
    text = cfg.read_text(encoding="utf-8")
    assert 'brain_route = "stock"' in text and word not in text and 'url = "http://192.0.2.10:8080"' in text
    assert body_config.load_config(cfg).brain_route == "stock" and cfg.read_text(encoding="utf-8") == text


def test_the_bot_keeps_no_route_migration_of_its_own():
    assert not hasattr(body_config, "migrate_stock_name")

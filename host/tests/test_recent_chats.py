import json
import stat

from maipai_bot_host.brain import recent_chats


def test_recent_chats_keep_last_50_with_private_permissions_and_clear(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    assert not recent_chats.path().exists()
    for index in range(55):
        recent_chats.record(f"question {index}", f"reply {index}")

    target = recent_chats.path()
    rows = json.loads(target.read_text(encoding="utf-8"))
    assert len(rows) == 50
    assert rows[0] == {"utterance": "question 5", "reply": "reply 5"}
    assert rows[-1] == {"utterance": "question 54", "reply": "reply 54"}
    assert stat.S_IMODE(target.stat().st_mode) == 0o600

    recent_chats.clear()
    assert not target.exists()


def test_recent_chats_are_disabled_by_default():
    from maipai_body.config import PackagesConfig

    assert PackagesConfig().recent_chats.enabled is False

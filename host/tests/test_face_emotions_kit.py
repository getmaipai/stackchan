"""Kit face names stay reachable through model mood tags."""

from __future__ import annotations

import json
from pathlib import Path

from maipai_bot_host import reply_tags
from maipai_body.bodies.stackchan.expression_map import REPLY_MOOD_FACE_MAP
from maipai_body.bodies.stackchan.face_vocabulary import FACE_VOCABULARY, resolve_face
from maipai_body.bodies.stackchan.xiaozhi.server import FIRMWARE_EMOTIONS

NEW = {
    "funny": "laughing",
    "crying": "sad",
    "loving": "love",
    "embarrassed": "worried",
    "cool": "happy",
    "relaxed": "content",
    "delicious": "happy",
    "kissy": "love",
    "confident": "happy",
    "confused": "doubt",
}
OLD_MOOD_FACES = {
    "happy": "happy",
    "sad": "sad",
    "surprised": "shocked",
    "angry": "angry",
    "doubt": "curious",
    "love": "love",
    "sleepy": "sleepy",
    "neutral": "neutral",
}


def test_all_logical_faces_resolve_to_a_kit_or_accepted_legacy_emotion():
    recipe_path = Path(__file__).parent / "golden" / "face-kit" / "recipes.json"
    kit_emotions = set(json.loads(recipe_path.read_text())["emotions"])
    accepted = kit_emotions | {
        "tired", "sleeping", "content", "joy", "excited", "curious", "worried",
        "love", "wink", "doubt", "doubtful", "serene", "closing", "listening", "dizzy",
        "neutral", "happy", "angry", "sad", "sleepy", "surprised", "thinking",
    }
    unknown = {
        logical: (resolve_face(logical, version), resolve_face(logical, "0.2.92"))
        for logical in FACE_VOCABULARY
        for version in ("0.2.93", "0.2.92")
        if resolve_face(logical, version) not in accepted
    }
    assert not unknown, f"unknown resolved kit faces: {unknown}"


def test_new_model_moods_resolve_through_the_kit_and_firmware_tables():
    for mood, fallback in NEW.items():
        parsed = reply_tags.parse_tag(mood)
        assert (parsed.kind, parsed.name) == ("mood", mood)
        cue = reply_tags.MOOD_CUE[mood]
        logical = REPLY_MOOD_FACE_MAP[cue]
        assert logical == mood
        assert resolve_face(logical, "0.2.93") == mood
        assert resolve_face(logical, "0.2.92") == fallback
        assert FIRMWARE_EMOTIONS[logical] == mood


def test_persona_lists_all_new_moods_and_old_mood_outputs_stay_fixed():
    suffix = reply_tags.persona_with_tags("You are kind.")
    assert all(f"[{mood}]" in suffix for mood in NEW)
    assert {mood: REPLY_MOOD_FACE_MAP[reply_tags.MOOD_CUE[mood]] for mood in OLD_MOOD_FACES} == OLD_MOOD_FACES

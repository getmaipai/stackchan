"""The lab host's dev/tool route lets the bench run the unit's self-check (self.diag.run, patch DG03): a read that answers the support bundle."""

from maipai_body.settings_page import SettingsBackend


def test_diag_run_is_a_dev_tool():
    assert "self.diag.run" in SettingsBackend.DEV_TOOLS


def test_speech_health_is_a_dev_tool_so_the_lab_can_read_it_with_check_true():
    """The hearing and speaking icons (HS01): {"check": true} reads the unit's engine report and the icon states without changing anything. The host's own push does not use this route."""
    assert "self.speech.health" in SettingsBackend.DEV_TOOLS


def test_avatar_status_is_a_dev_tool_so_the_lab_can_read_the_camera_frames_path():
    """Patch SF44: self.avatar.status is a read-only report (connected, frames sent, why a frame was skipped); the lab reads it after a flash."""
    assert "self.avatar.status" in SettingsBackend.DEV_TOOLS


def test_face_set_and_character_status_are_dev_tools_so_the_lab_can_switch_the_live_face_variant():
    """Patch SF250: self.face.set {variant, mouth, brows, night} picks the face variant (0 tall eyes, 1 the old Big eyes); self.character.status reads what is on screen."""
    assert "self.face.set" in SettingsBackend.DEV_TOOLS
    assert "self.character.status" in SettingsBackend.DEV_TOOLS


def test_offline_phrase_is_a_dev_tool_so_the_lab_can_make_the_unit_speak_for_an_echo_test():
    """A lab echo test needs the unit to play a spoken clip on its own speaker without a person or the Mac speaking (group refused, no dry run)."""
    assert "self.audio.offline_phrase" in SettingsBackend.DEV_TOOLS


def test_the_lab_switch_can_check_the_care_rest_sound_and_listen_tools_after_a_load():
    """Patches MC01, SL01, SR01 and LW01: their checks after a load are run through the lab host, with no cable."""
    for name in ("self.mood.get", "self.mood.rule", "self.rest.get", "self.rest.set", "self.audio.last_sounds", "self.audio.listen", "self.audio.play_sound"):
        assert name in SettingsBackend.DEV_TOOLS, name

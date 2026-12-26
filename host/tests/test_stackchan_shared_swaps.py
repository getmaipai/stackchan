"""StackChan runs the shared definitions of the spoken volume command, the voice alarm and timer words, and the earcon rules:
its own modules are only the seam (the speaker, the timer service, the firmware's sound list and its step of 15)."""

from __future__ import annotations

from maipai_bot_host.initiative import voice_timers
from maipai_bot_host.speech import earcon_rules, volume_command

from maipai_body.bodies.stackchan import alarm_commands, sounds, volume


def test_the_volume_words_are_the_shared_ones():
    assert volume.VolumeCommand is volume_command.VolumeCommand
    assert volume.confirmation is volume_command.confirmation


def test_the_volume_step_is_stackchans_own_and_its_name_is_ignored():
    assert volume.STEP == 15
    assert volume.next_level(40, volume.VolumeCommand("up")) == 55
    assert volume.parse_volume_command("stack chan volume up").kind == "up"


def test_the_alarm_words_are_the_shared_ones():
    assert alarm_commands.parse_alarm_command is voice_timers.parse_alarm_command
    assert alarm_commands.AlarmControl is voice_timers.AlarmControl


def test_the_earcon_rules_are_the_shared_ones():
    assert isinstance(sounds.RULES, earcon_rules.EarconRules)
    assert sounds.RULES.earcons == sounds.EARCONS
    assert sounds.ChimeGate is earcon_rules.ChimeGate

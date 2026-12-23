# Speech

System `speech`, layer 2 (Voice). Owner: firmware track. State on StackChan: built.

Owns the speaker, the play queue, volume and the sound policy. Plays replies and sounds, and keeps quiet when asked.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L2_VOICE` |
| Loads | always |
| Memory and CPU budget | internal 9 KB, dma 4 KB, psram 128 KB, flash 50 KB, cpu 15% (cap) |
| Capabilities | speaker |

Never:

- break the quiet policy except for an urgent ring
- move the mouth itself
- play while muted

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Speaker and play queue (`speech.player`) | driver | built | `self.audio.play_sound`, `self.audio.notify`, `self.bench.say_test` | `playback`, `sound_played` | `host/tests/test_stackchan_sounds.py`, `host/tests/test_vu_tools_audio.py` |
| Volume (`speech.volume`) | service | built | `self.audio_speaker.set_volume` | none | `host/tests/test_stackchan_volume.py`, `host/tests/test_volume_hint.py` |
| Sound and quiet policy (`speech.policy`) | service | built | `self.audio.set_sound_policy`, `self.audio.last_sounds`, `self.audio.listen`, `self.audio.sound_info`, `self.audio.quiet_now`, `self.audio.hourly_chime` | none | `host/tests/test_stackchan_sounds.py` |
| Earcon family (`speech.earcons`) | asset | built | none | none | `host/tests/test_render_unit_sounds.py` |
| Offline phrases and lines (`speech.offline`) | service | built | `self.audio.offline_phrase`, `self.lines.say` | none | `host/tests/test_offline_lines.py`, `host/tests/test_offline_clips.py`, `host/tests/test_offline_clips_unit.py` |
| Filler sound while thinking (`speech.filler`) | behavior | built | `self.filler.play`, `self.filler.status` | none | `host/tests/test_vu_tools_pages_filler_mood.py` |
| Caption text for the subtitle strip (`speech.captions`) | adapter | built | none | none | `host/tests/test_stackchan_captions.py` |
| Host reply playback and speech clients (`speech.host_voice`) | adapter | built | none | none | `host/tests/test_speech_playback.py`, `host/tests/test_tts_playback.py`, `host/tests/test_speech_backend.py` |
| Streamed reply to speakable sentences (`speech.host_reply_stream`) | adapter | built | none | none | `host/tests/test_reply_streaming.py`, `host/tests/test_reply_tags.py` |

Design notes: `docs/design/foundation/ARCHITECTURE.md`, `docs/design/foundation/70-voice-wake-and-listening.md`.


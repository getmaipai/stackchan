# Dance and music

System `dance`, layer 5 (Extras). Owner: firmware track. State on StackChan: built.

A little dance on request, and a music dance that listens, shows it likes the beat and dances along. Every head move goes through the motion door.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_MUSIC_DANCE` |
| Loads | on_demand |
| Memory and CPU budget | internal 2 KB, dma 0 KB, psram 16 KB, flash 50 KB, cpu 3% (cap) |
| Capabilities | head_pan_tilt |

Never:

- write a servo (every move goes through motion::request as the dance source)
- keep dancing when the head is refused
- send music audio anywhere

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Little dance and extras (`dance.routine`) | behavior | built | `self.robot.dance`, `self.robot.dance_list`, `self.robot.stop_dance` | none | `host/tests/test_stackchan_dance.py`, `host/tests/test_virtual_unit_dance.py`, `host/tests/test_dance_ladder_refused.py` |
| Music feature and beat dance ladder (`dance.beat`) | service | built | `self.music.get_status`, `self.music.set`, `self.music.stage` | none | `host/tests/test_stackchan_dance_ladder.py`, `host/tests/test_stackchan_music_dance.py` |
| Dance session on a synthetic beat (`dance.session`) | service | built | `self.dance.session` | none | `host/tests/test_dance_session.py` |
| Music dance and song naming (`dance.host_music`) | adapter | built | none | none | `host/tests/test_music_dance.py`, `host/tests/test_stackchan_dance_to_music.py` |

Design notes: `docs/design/foundation/10-movement-system.md`, `docs/design/foundation/ARCHITECTURE.md`.


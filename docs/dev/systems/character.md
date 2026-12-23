# Character

System `character`, layer 4 (Face and character). Owner: host track. State on StackChan: idea.

Who the robot is: identity, personality, look, behavior and memory. One model for every bot; a body fills in the facets it can.

| Setting | Value |
|---|---|
| Switch | `CONFIG_MAIPAI_L4_FACE` |
| Loads | always |
| Memory and CPU budget | not measured yet |
| Capabilities | none |

Never:

- touch a servo, a pixel or the speaker directly
- send persona or memory text to a hosted vendor

## Components

| Component | Type | State | Tools | Events | Tests |
|---|---|---|---|---|---|
| Identity: id, name, language, wake phrase (`character.identity`) | asset | built | `self.character.set`, `self.character.clear`, `self.character.status` | `character_changed` | `host/tests/test_characters.py`, `host/tests/test_character_store.py` |
| Personality: persona text and voice (`character.personality`) | adapter | built | none | none | `host/tests/test_character_voice.py` |
| Look: face recipe, colors, pack (`character.look`) | asset | built | none | none | `host/tests/test_character_pack.py` |
| Behavior: moods, idle habits, reactions (`character.behavior`) | behavior | designed | `self.character.pose`, `self.mood.get`, `self.mood.rule`, `self.mood.test`, `self.rest.get`, `self.rest.set`, `self.reaction.get_table`, `self.reaction.set_table`, `self.reaction.reset`, `self.reaction.test` | none | `host/tests/test_emotions_table.py`, `host/tests/firmware/reaction_core_test.c` |
| Memory: what this character remembers (`character.memory`) | adapter | idea | none | none | none yet |

Design notes: `docs/design/characters.md`.


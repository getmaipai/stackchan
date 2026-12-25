# Settings justification (owner decision 20)

One row per `robot.toml` key: who needs it, what it costs, why the default is not enough, and the disposition from `host-choices-audit.md`. `scripts/choices-check.py` fails when a key has no row.

| Key | Who needs it | Cost | Why the default is not enough | Disposition |
|---|---|---|---|---|
| `brain` | anyone | one question | Home or your own stack is a real choice | keep |
| `brain_route` | anyone | one question | hosted by M5Stack/Xiaozhi or custom is a real choice, and voice leaves the home on one of them (decision 34) | keep |
| `units` | a home with several robots needing different models | a table to write | global settings cover most homes | advanced |
| `llm.url` | own-stack users | an address | no address can be guessed | keep |
| `llm.model` | own-stack users | a name | the server decides the names | keep |
| `llm.stt_url` | own-stack users | an address | no address can be guessed | keep |
| `llm.tts_url` | own-stack users | an address | no address can be guessed | keep |
| `llm.tts_voices` | users who want a choice of voices | a short list | a server that has no voice list, and a built-in multi-speaker model, cannot be asked what they offer | advanced |
| `llm.tts_voices_dir` | users who keep voices in another folder | a folder | the voices are found beside the model, so a folder elsewhere cannot be guessed | advanced |
| `llm.tts_engine` | people who want a more natural built-in voice than Piper | one word: piper, kokoro or kitten | Piper stays the default because Kokoro needs a 132 MB download, about 650 MB of memory and takes 1.5 s to start a reply (docs/design/voices.md) | advanced |
| `llm.tts_pack_dir` | users who keep the Kokoro or Kitten package outside the stack folder | a folder | the package is found beside the Piper voice, so a folder elsewhere cannot be guessed | advanced |
| `llm.api_key_env` | a server that needs a key | a variable name | most local servers need none | advanced |
| `llm.persona` | people who want a different voice of the robot | some writing | a neutral persona is set | advanced |
| `llm.timeout_seconds` | slow models | a number | 30 s fits talking | advanced |
| `llm.history_messages` | long chats | a number | 8 keeps the prompt short so the first word comes sooner | advanced |
| `llm.keep_warm_seconds` | models that unload when idle | a number of seconds, 0 is off | one tiny request every 90 s keeps the first word quick; a metered model may want 0 | advanced |
| `llm.max_tokens` | longer spoken answers | a number | 120 ends a spoken reply early and keeps the voice quick | advanced |
| `llm.stt_model_dir` | the local stack | a folder | written by the install | automatic |
| `llm.tts_model` | the local stack | a file | written by the install | automatic |
| `llm.tts_tokens` | none by hand | a file | found beside the model | automatic |
| `llm.tts_data_dir` | none by hand | a folder | found beside the model | automatic |
| `home.url` | Home users | an address | Home cannot be guessed | keep |
| `home.language` | anyone | a code | taken from the first choice | automatic |
| `home.quiet_hours_from` | a household | a time | the robot cannot know bedtime | keep |
| `home.quiet_hours_to` | a household | a time | the robot cannot know waking time | keep |
| `voice.speculative_reply` | own-stack users who want the robot to start speaking sooner | extra model work that may be canceled if the final transcript differs | waiting for the final transcript adds latency | advanced |
| `voice.duplex` | a robot paired with Home whose owner wants to talk over a reply | one open voice socket to Home while the robot is awake | turn-by-turn voice cannot hear a person while the robot speaks | advanced |
| `packages.memory_notes.enabled` | people who want notes | one switch | off costs nothing; notes are a choice | keep |
| `packages.memory_notes.people` | note keepers | names | names cannot be derived | keep |
| `packages.memory_notes.default_person` | a one-adult home | a name | a risk the owner chooses | keep |
| `packages.memory_notes.folder` | people who store notes elsewhere | a path | a private default folder exists | advanced |
| `packages.smarter_understanding.enabled` | people on the built-in model who want tools picked well | one switch | off costs no memory; the 25 MB router is a choice | keep |
| `packages.recent_chats.enabled` | people reviewing an odd answer from MaiPai Mini AI | up to 50 utterance and reply pairs stored locally | chat text should not be kept unless the owner asks for review | keep |
| `packages.chat_memory.enabled` | people who want the built-in model to remember small things they said before | up to 150 plain facts in a local notes file | the warm callback needs a few stored facts; on by owner decision 2026-12-07, local only, off while a child is near, one button clears it | keep |
| `packages.home_assistant.enabled` | Home Assistant users | one switch | off costs nothing | keep |
| `packages.home_assistant.url` | Home Assistant users | an address | cannot be guessed | keep |
| `packages.home_assistant.token_env` | Home Assistant users | a variable name | the token is never written in the file | keep |
| `packages.home_assistant.trigger` | people who dislike the phrase | a phrase | 'home assistant' works | advanced |
| `packages.home_assistant.cameras` | people with cameras | names | cannot be derived | keep |
| `packages.home_assistant.allow_plain_http` | a plain-http server | a safety relaxation | https is the default | advanced |
| `packages.home_assistant.allow_unidentified` | homes without voice recognition | a safety relaxation | refusing is the safe default | advanced |
| `packages.home_assistant.speakers` | homes with several people | names | cannot be derived | keep |
| `packages.coding_companion.enabled` | developers | one switch | off costs nothing | keep |
| `packages.coding_companion.show_request_text` | developers | a privacy choice | the safe default shows less | advanced |
| `packages.coding_companion.port` | a busy port | a number | the default port works | advanced |
| `packages.pantry.enabled` | people who want jokes, riddles and trivia the robot keeps | one switch | off costs nothing and imports nothing | keep |
| `packages.pantry.languages` | homes that use more than English | a list | one language is the right default | advanced |
| `packages.pantry.daily_cap` | people with a paid or slow model | a number | 200 calls a day is safe for most; a metered model needs a lower one | advanced |
| `packages.pantry.adult_humor` | adults who want a grown-up shelf | one switch | kids only is the safe default, and the owner must choose otherwise | keep |
| `packages.pantry.folder` | people who store it elsewhere | a path | a private default exists | advanced |
| `packages.interpreter.enabled` | people who want a spoken sentence shown translated | one switch | off costs nothing and imports nothing; the dashboard also has its own on switch | keep |
| `packages.interpreter.target_language` | homes that translate into one language mostly | a choice of six | Spanish is a guess; the dashboard changes it live | advanced |
| `packages.language_coach.enabled` | people who want lessons, flash cards and a quiz | one switch | off costs nothing and imports nothing | keep |
| `packages.web_search.enabled` | own-LLM users who ask for recent facts | one switch; searches send the spoken question to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo) | off keeps questions at home; the owner must choose network search | keep |
| `packages.language_coach.folder` | people who store progress elsewhere | a path | a private default exists | advanced |
| `packages.wake_word_maker.enabled` | people who want a wake word | one switch | off costs nothing | keep |
| `packages.wake_word_maker.folder` | people who store it elsewhere | a path | a private default exists | advanced |
| `settings.lan` | people who use a phone | opens the page to the network | a risk the person must choose | keep |
| `discovery.advertise` | a home with a robot that searches for its host | a small multicast announcement on the home network only (one record, LAN interfaces, never the internet) | on lets a robot find this computer without typing an address; a person on a shared or filtered network turns it off | keep |
| `remote.enabled` | people who want remote control | a risk | off is the safe default | keep |
| `link.require_proof` | a home updating a robot's firmware | a weaker link while it is false | true is the safe default; false only bridges an old robot that fails its proof (decision 39) | advanced |
| `update.source` | people who run their own releases | a path | the host's own release is the default | advanced |
| `update.trusted_key` | people who run their own releases | a key file | the owner's key is the default | advanced |
| `update.host_key` | everyone who updates the host | pins the release key; the update refuses to run without it | a key is never shipped inside the code a hacked download could replace | keep |
| `update.preset` | none | a choice | follows the installed image; to be removed with one image | advanced |
| `local_stack.enabled` | none by hand | internal | written by the Brain page | automatic |
| `local_stack.choice` | none by hand | internal | written by the Brain page | automatic |

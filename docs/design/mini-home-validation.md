# Mini AI and MaiPai Home: validation (2026-12-07)

Status: checked against `origin/main` (c10326aa). Evidence: `host/tests/test_mini_home_routes.py` (9 tests, new) and a read-only probe of the live hub.

## The routes

The host has one answering brain per unit. The brain is chosen by `robot.toml` and a per-unit override.

| Route | robot.toml | Who answers | Tools, search, personality, date line |
|---|---|---|---|
| Mini AI (built-in) | `brain = "llm"`, `brain_route = "custom"`, `[local_stack] enabled = true`, `[llm] url = http://127.0.0.1:8081`, model one of the built-in names | `OwnLLMBrain` to the host-managed llama-server | ON (`local_tools.built_in_model_active`) |
| Home, turn client | `brain = "home"`, `[home] url`; unit pairs with the hub | `HomeBrain` / `backend.turn(base, cookie)` to Home's turn stream | OFF: the host sends only the words; Home owns its own prompt |
| Home, OpenAI-style door | `brain = "llm"`, `[llm] url` = Home's address, `api_key_env` names the key variable | `OwnLLMBrain` to Home's `/v1/chat/completions` | OFF (address is not the built-in one) |
| Custom LLM url | `brain = "llm"`, any other `[llm] url` | `OwnLLMBrain` | OFF |
| Cloud LLM url | same, with `api_key_env` | `OwnLLMBrain` | OFF |
| Stock (M5Stack) route | `brain_route = "stock"` (refused today: `HOSTED_PROVEN` is false) | the vendor | OFF even with the built-in address |

Selection code: `config.build_brain`, `units.UnitRegistry.has_own_llm` (a unit with its own `llm.url` leaves Home; with `brain = "home"` and no unit model the Home turn client answers), `bodies/stackchan/turn.py::_turn_for`. StackChan imports no Home code: the turn client speaks Home's HTTP stream and the door speaks the OpenAI shape (`docs/design/repo-boundaries.md`).

## Results

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Live hub reachable | PASS | `127.0.0.1:3000` answers (`/api/health` 401 without a key, the app page 200). Port 8787 is a dev port and has no listener; the installed hub (tag `sha-c802c14`) serves 3000 |
| 2 | Door auth | PASS | `POST /v1/chat/completions` with the key from `~/.config/maipai/stackchan-home-key`: 200. A wrong key: 401 |
| 3 | One tiny completion | PASS | model `maipai`, `temporary: true` (nothing stored), reply "OK.", 0.98 s |
| 4 | Model list | N/A, not a failure | `GET /v1/models` on the hub returns the app page (200, HTML), not JSON. The door serves chat only. `stackchan check` only tests that the address answers, so it still passes; do not build a model picker on `/v1/models` for Home |
| 5 | Mini AI: tools, search, personality, date line ON | PASS | `test_built_in_route_has_tools_search_personality_and_the_date_line`: "2 plus 3" answered locally with no model call; the search package was asked; the prompt starts with the date line and carries identity and tone |
| 6 | Home door, custom url, cloud url, hosted-with-built-in-address: all OFF | PASS | `test_every_other_llm_route_has_no_tools_no_search_no_personality_no_date` (4 cases): the model receives the text unchanged, the search spy is never called, the prompt is the persona alone (no date line) |
| 7 | Home turn client: no host prompt, no handlers | PASS | `test_home_brain_route_has_no_host_prompt_and_no_handlers`: the words reach the turn client with only `speaker_evidence`, `present`, `conversation_id`, `ask_answer` |
| 8 | Unit choice follows the route | PASS | `test_unit_choice_follows_the_route`: `brain = "home"` has no own model; any `llm` route does; a unit-level model leaves Home |
| 9 | Home unreachable or refusing | PASS | `test_home_unreachable_or_refusing_says_the_offline_line...`: `TurnLinkLost` and `TurnAuthFailed` give the canned unreachable line, not the plain apology, and never switch to the mini model. Existing: `test_unreachable_hub_uses_offline_spoken_line`; a pantry game continues from the library |
| 10 | Wider suite | PASS apart from known failures | `-k "home or brain or route or own_llm or local_tools or web_search"`: 639 passed, 3 failed (`test_usb_home` Face groups, `test_home_cards` chrome, `test_brainwiz` tier-one `cs` row: all on the known-failure list, none touch these routes), 1 skipped |

## What could not be verified, and why

- A real end-to-end spoken turn through the live hub from a robot: it needs the robot lease and audio, which this run was told not to use.
- The exact words of the unreachable line on the robot: the host plays the clip `line.unreachable` from the offline bundle; the firmware's own "I can't reach my home base right now." (group `no_host`) is a separate line for the unit-to-host link. Both are unchanged.
- A model list from Home: not served (check 4).
- Live `robot.toml` is the mini AI (`qwen2.5-1.5b-instruct`, local stack on) and was not read for any write; every test used a temp copy through `MAIPAI_ROBOT_TOML`.
- Nothing on the live hub was restarted, shipped or changed; the single chat call was marked temporary.

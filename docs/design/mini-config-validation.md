# Mini AI configuration validation

Placement: host brain half, validation evidence. Verdict: SKIP (no new feature; one gate fix and tests).
Date 2026-12-07. Everything ran in temp folders with a mocked downloader; the live host's files and port 8081 were only read.

## Checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Picker suggests a tier from memory and backend: Mac GPU 4/8/16/32/128 GB gives tiny/small/medium/large/large; Linux CPU-only 4/8/16/32/128 GB gives tiny/tiny/small/medium/medium; Linux GPU 8/16/32 GB gives small/medium/large; Linux arm64 CPU 16 GB gives small | PASS | `tests/test_mini_first_install.py::test_the_picker_preselects_the_tier_for_memory_and_backend` (14 rows) |
| 2 | Overview lists the four tiers in order | PASS | same test |
| 3 | First install of each tier writes robot.toml that loads back: `brain=llm`, `brain_route=custom`, url `http://127.0.0.1:8081`, model name per tier, `local_stack.choice`, speech paths | PASS | `test_a_first_install_writes_the_tier_and_the_shipped_defaults` (4 tiers) |
| 4 | Defaults after a first install: web search ON, remember-things ON, keep-chats-for-review OFF, history 8, persona present | PASS | same test (`packages.web_search`, `chat_memory`, `recent_chats`, `llm.history_messages`) |
| 5 | Stop words default ON for a robot that never chose | PASS | `tests/test_stop_words_playback.py:209` asserts `store.get(...).get("stop_words", True)`; the connect hook uses the same default (`app.py` `on_connect`) |
| 6 | Built-in-model gate (tools and search) accepts every tier | FAIL before, PASS now | The gate listed only `qwen2.5-1.5b` and `qwen2.5-1.5b-instruct`, so Tiny, Small, Medium and Large got no tools or search. Fixed in `brain/local_tools.py` to accept every name in `catalog.MODEL_NAMES`; test `test_every_tier_and_the_legacy_model_count_as_the_built_in_model` |
| 7 | Live host's config counts as the built-in model | PASS | Read-only copy of the live robot.toml loaded with this code: `brain=llm`, route `custom`, `local_stack.enabled`, `choice=better`, url `127.0.0.1:8081`, model `qwen2.5-1.5b-instruct`; `built_in_model_active` is True, web search, remember-things ON, keep-chats OFF |
| 8 | Legacy Qwen2.5 1.5B keeps working and is offered an upgrade without a download | PASS | `test_the_legacy_1_5b_install_keeps_working_...`: installed choice maps to `legacy_better`, overview offers all four tiers, model file untouched, nothing fetched by looking |
| 9 | Changing tier uses the swap flow (remove, then install) and never installs over an existing one | PASS | same test: install over an installed stack is refused; after `remove` the medium install writes `choice=medium` and the Medium model name; the page's Replace button calls brain/remove then brain/install (`settings_ui_p_aipaths.py`) |
| 10 | Live hearing and nothing to download at start | PASS | Installed hearing is Moonshine tiny only (`local-stack/stt`), robot.toml points at it; host log 15:06 shows `stt=ok tts=ok`; stop-word model is already in `hostdata/models`; the hearing upgrade to base is offered, not forced |
| 11 | Live model answers on 8081 | PASS | `GET /v1/models` returned the 1.5B file; nothing was started or stopped |
| 12 | Targeted tests | PASS with known noise | 228 passed, 9 failed: 7 known i18n rows (nl pl tr sv da nb cs) and 2 `test_stop_words_playback` kws-import tests that pass alone (11 passed) and fail only in the combined run (test order, not this change) |

## Cleanup

- No benchmark `llama-server` processes were running. Deleted `/tmp/mini-models` (15 GB: Phi-4 mini and SmolLM3 weights, voice samples). Kept its two result files in `docs/design/mini-models-raw/`.
- Removed empty `~/scratch/maipai-weights/msi-mini` and `stop-kws`. The other folders there belong to other experiments and were left.
- MSI laptop: `~/mini-test` (80 MB, no process running from it) removed.
- Worktrees under `.claude/worktrees`: 42 removed with their branches (clean, nothing unlanded by `git cherry origin/main`, idle over 12 hours, no process in them). 66 remain.
- Left on purpose, doubtful: `stackchan-wt-api84` (79 uncommitted files), `stackchan-wt-api10`, `-api13`, `-gate` (one unlanded commit each), `stackchan-wt-firmware` (6 dirty), `bigeyes-anim`, `arcade-spike` (dirty), and every worktree of a session still running.

## Not verified

- No real download, no audible test, no robot lease, no flash.
- The picker's look in a browser (the logic and the page code path were tested, not screenshots).
- The live host runs the 1.5B model and a custom persona line in robot.toml, so the warm personality text for the new tiers was not exercised live. The host was not restarted.
- Tiny, Small, Medium and Large first token and quality are the measured numbers in `mini-models.md`, not re-measured.

# Language coach and interpreter (two host packages)

Status: plan, nothing built (2026-11-19). Owner decision: both are host packages like `host/maipai_packages/pantry`, off by default, near-zero unit memory, no new unit storage.

Placement: host (`host/maipai_packages/interpreter/` and `host/maipai_packages/language_coach/`). Not unit, not Home. Imported only when switched on in `robot.toml`. No Home code, no identity code.
Verdict: REBUILD. Nothing exists to port (the audit of 2026-11-19 found no translation or learning code). Reused as they are: the caption path (36-character rows, `bodies/stackchan/captions.py`), the pantry record kinds and seed loader pattern, the brain adapter for the own-LLM route, the six interface languages.

## Memory row
| Where | Flash | RAM while on | RAM while off |
|---|---|---|---|
| Unit | 0 | 0 beyond the captions it already shows | 0 |
| Host | seed files (below) | a few hundred KB | 0 (not imported) |

## A. Interpreter
You speak, the robot shows the translation as captions in the language you pick, and can say it aloud.
- One toggle and one target language on the dashboard (More, Interpreter). Off by default.
- The host turns the heard sentence into a translation with the own model, through the brain adapter, one short request. Captions are cut to 36 characters a row by the existing code. Speaking it uses the voice already set for that language.
- Routes: own model, works. Home: hand off to Home when it offers translation, otherwise say so. Hosted: the controls are hidden and nothing is sent.
- Nothing is stored. The sentence goes to the model the person chose and nowhere else.

## B. Language coach
Flash cards, a "walk me through basic phrases" lesson and a quick quiz, for the household's language pairs.
- Content is seed data: original text, one phrase pack per language, lines at most 36 characters, plain captions. The record kinds are the pantry's line and object kinds; a new kind only if a test shows one is needed.
- Modes: lesson (greetings, numbers, food, directions, in order), flash cards (card shows the phrase, tap shows the answer), quick quiz (pick the right meaning, five questions).
- Progress (cards seen, quiz scores) is one small file on the host per person and language. Works offline from seed data. The model only adds extra cards, and those are marked as model-made.
- Routes: seed data works on every route. Extra cards need the own model or Home. Hosted: seed only, no extra cards, nothing sent.

## Seed size (five languages beyond English)
Languages: es, fr, de, pt, it. Four topics of 20 phrases each, plus numbers 1 to 20, per language: about 100 lines a language, 500 lines in all, 36 characters at most, roughly 30 KB of JSON for the five. Original text written for this project, no copied course material.

## Review
Native-speaker review of every phrase pack is required before the packs are called good. Flagged in the owner hands-on list (`docs/dev/open-questions.md`) as "needs a person". Until reviewed the dashboard labels the packs "not yet reviewed by a native speaker".

## Build order
1. Tests first for the store, the seed loader, the lesson and quiz logic, route handling and the 36-character rule.
2. The interpreter request path and caption output.
3. The dashboard pages (toggle, language, lesson, cards, quiz) as `settings_ui_p_*` modules.
4. User page, seed files, review flag.

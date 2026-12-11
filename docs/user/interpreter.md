---
title: "Interpreter (optional package)"
type: explanation
audience: user
---

# Interpreter (optional package)

Say a sentence and the robot answers with its translation, shown as captions and, if you like, spoken. It is off by default. The sentence goes to the model you chose and nowhere else, and nothing is stored.

## Turn it on
1. In `robot.toml` add `[packages.interpreter]` with `enabled = true`. Optional: `target_language` (`en`, `es`, `fr`, `de`, `pt` or `it`) sets where the page starts. Restart the host.
2. Open the dashboard, then AI, then Interpreter.
3. Switch on **Translate what I say** and pick **Translate into**.
4. Optional: open the fold and use **Speak it**. On (the default) the robot says the translation and shows it. Off shows captions only and the robot stays quiet.

Turning the package on does not start translating. The switch on the page does, and it is off again after a restart.

## What it does
While the switch is on, each sentence you say is sent to your own model in one short request. The robot shows the translation as captions of up to 36 characters a row and, with **Speak it** on, says it aloud. While the switch is off, the robot works as usual.

While it is on, your sentences are translated, not answered. Switch it off on the page to talk to the robot again.

## Which AI
| AI | What happens |
|---|---|
| Your own model | It works. You need a model set on the AI page. |
| MaiPai Home | Home translates when it offers translation. If it does not, the page says so and shows no controls. Choose your own model to use the interpreter here. |
| Hosted | The controls are hidden and nothing is sent. |

## What it keeps
Nothing. The page stores no sentences, no translations and no history. The switch, **Speak it** and the language live in memory only.

## What is not built yet
- Whether the unit's screen holds each caption-only row for the full reading time is checked on the unit, not in the host tests. The host sends one `tts start`, one caption per row with no audio, then `tts stop`.

## If it does not work
- "No model is set": choose an AI on the AI page.
- "The model did not answer": check that your model is running, then say the sentence again.

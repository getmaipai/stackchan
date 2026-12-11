---
title: "Language coach (optional package)"
type: explanation
audience: user
---

# Language coach (optional package)

Off by default. When you turn it on, you can learn basic phrases in Spanish, French, German, Portuguese or Italian from the settings page: a short lesson, flash cards and a five question quiz. It works with no model and no internet.

The phrase packs are **not yet reviewed by a native speaker**. The page says so, and the packs are original text written for this project. If you speak the language and see a mistake, tell us.

## Turn it on

In `robot.toml` set `enabled = true` under `[packages.language_coach]` and restart the host. Then open the settings page, **AI**, and choose **Language coach**. With the package off, the row is not there and the host loads none of its code.

## What is in it

Each language has 100 short phrases in five topics of 20: greetings, numbers (1 to 20), food, directions and everyday words. Every phrase and every English meaning is 36 characters or fewer, so it reads cleanly as a caption.

- **Lesson.** Walks you through greetings, numbers, food and directions in that order, six phrases at a time. Press **Next** and the lesson moves on to phrases you have not seen yet.
- **Flash cards.** Pick a topic. A card shows the phrase; tap it to see the English meaning.
- **Quick quiz.** Five questions. Each shows a phrase and three possible meanings. At the end you see your score and the right answers.

## Ask by voice

While the package is on you can say "walk me through basic phrases", "teach me Spanish phrases", "start a language lesson" or "quiz me". The robot starts in the language you last picked on the page (or the one you name) and reads one phrase with its meaning, shown as captions of up to 36 characters and spoken. Each lesson request gives the next phrase you have not heard yet, and the household file records it as seen. A quiz request reads one question with three possible meanings. The robot does not score answers by voice; use the page's **Quick quiz** for a score. While the package is on, "quiz me" means this quiz. With the package off, the same words are an ordinary sentence for your model (and "quiz me" starts trivia as before). During a voice game, "quiz me" stays with the game.

## Progress

The host keeps one small file per person and language in the `language-coach` folder beside the pairing file: which cards you have seen and your last ten quiz scores. Type a name under **More settings**, **Person**, to keep your own progress; with no name, the household file is used. The robot does not recognize who is talking, so you choose the name. **Delete progress** removes that file.

## More cards from your own model

If you set a model on the [AI page](choose-a-brain.md), **Flash cards** shows **More cards**. Your model writes up to 20 extra phrases for the topic you picked. The host keeps only the ones that fit in 36 characters, hold no blocked word and repeat nothing, and marks each one **Model-made** wherever it shows. A language keeps at most 100 model-made cards. The request goes to the model address you already set and nowhere else.

## Which route you use

- **Your own model:** the built-in cards always work, and More cards works.
- **MaiPai Home:** the built-in cards work. More cards uses the model address in `robot.toml`; a Home version of More cards is not built yet.
- **Hosted:** only the built-in cards. Nothing is sent, and More cards is hidden.

## Limits

The robot holds none of this: the settings page runs the lessons and the robot only shows captions it already shows. By voice the coach reads only the first phrase or question of a request; answering a quiz question out loud is not built yet. Delete the `language-coach` folder to remove everything the package kept.

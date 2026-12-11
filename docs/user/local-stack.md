---
title: "Install MaiPai Mini AI"
type: how-to
audience: user
---

# Install MaiPai Mini AI

Use this to try the robot with nothing else to set up. The host downloads a small language model, Moonshine base int8 speech-to-text (250 MB), and a text-to-speech voice, runs them on this computer, and keeps them in one folder it manages.

## Before you press Download

The page shows, before it starts:

- How much it downloads, how much disk it needs, how much memory it needs, and how much is free.
- The sites it downloads from. Nothing else is contacted.
- Which of the four bundles it suggests for this computer. See [Choose your AI](choose-a-brain.md) for each model, hearing model, voice, download size, and running-memory estimate.

Models used: Qwen2.5 and Qwen3 (Apache-2.0), Moonshine (MIT; the base model is a 250 MB download and about 500 MB of running memory, and Tiny keeps the smaller tiny model), and Piper's public-domain LJSpeech voice. The Piper download also includes eSpeak-NG phoneme data under GPL-3.0-or-later. The language model runs in llama.cpp (MIT). Each model file is checked against a fixed checksum, and a file that does not match is thrown away. The download also fetches the 17.6 MB stop-word model from github.com into the models cache, which the robot needs to hear "stop" while it talks, even without MaiPai Home.

## Install

1. Open **AI** in the dashboard and click **MaiPai Mini AI**.
2. Pick **Tiny**, **Small**, **Medium**, or **Large** and press **Download**.
3. The button says **Starting...** at once and the page shows one progress bar for the whole install: the file it is on, how many megabytes are done, the speed and the minutes left. Press **Stop** at any time. Stopping keeps the downloaded parts, and **Download** continues from them.
4. When it finishes, the page says **In use now**. The host also tested one turn and measured how long this computer took to answer.

You will know it worked when the **In use now** tag sits on MaiPai Mini AI.

To change to another bundle later, pick it and press **Download**. The new AI is downloaded and checked first, and your current AI keeps working until the new one answers a test question. Only then are the old files removed. If anything fails, or you press **Stop**, your current AI keeps running untouched.

If MaiPai Mini AI was already installed with Moonshine tiny, it keeps using tiny without downloading anything. On the AI page, press **Better hearing: download 250 MB** to add base and switch speech recognition. The tiny files stay on disk.

## Update it

When the host knows a newer version of a part, the **Mini AI** chip on Home turns amber, and the AI page lists it under **Updates**. See [Update MaiPai Mini AI](mini-ai-updates.md).

## Remove it

Press **Remove MaiPai Mini AI**. The downloaded files and the settings lines go. Your other settings stay. Picking another way on the AI page removes it too, after you confirm.

## If it fails

The page says which file failed and why, in plain words. Check your connection and press **Download** again. A checksum failure means the download was damaged: it is thrown away, and nothing is half installed.

It works on a Mac and Linux. CPU-only computers are suggested a smaller tier because replies can take longer. See the measured tier comparison.

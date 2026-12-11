---
title: "Pick and test the robot's voice"
type: reference
audience: user
---

# Pick and test the robot's voice

Open **Personalize**, then **Voice**. You see the voices this computer can speak with, a **Test voice** button, and a **Play** button on each voice. Pick one and the robot uses it from its next reply. No restart.

This page is for the built-in speech that comes with MaiPai Mini AI. With your own speech server the list is your server's. With MaiPai Home or a hosted AI, the AI you chose sets the voice and the list is not shown.

## Hear a voice

1. Press **Play** on a voice, or **Test voice** for the voice that is in use.
2. The robot says one short line, such as "Hi, I'm your robot. I sound like this." It uses the voice, speed and pitch you chose, and it plays on the robot's own speaker.
3. The button reads **Playing...** and then goes back to normal.

You can test once every 3 seconds. The robot will not play a sample while it is talking, muted or in full quiet. The page tells you which one it was.

If the robot is not connected, the page says so and plays a short preview (up to 5 seconds) in your browser instead.

## Pick a voice

Each row shows the voice's name, accent, quality, size and license. A check mark means the voice is on this computer. The one with **In use** is the one the robot speaks with. Press a row to switch. Your pick is saved for this robot.

## Add a voice

Voices that are not on this computer show **Download** and their size. Press it and watch the progress bar. **Stop** removes the partly downloaded file. Nothing downloads until you press the button, and each file is checked against a fixed checksum before it is installed. When it finishes, select the voice to use it.

| Voice | Accent | Download | License |
| --- | --- | --- | --- |
| Joe | American English, male | about 21 MB | CC0 1.0 |
| Kristin | American English, female | about 21 MB | Public domain |
| Norman | American English, male | about 21 MB | Public domain |
| Alba | British English, female | about 21 MB | CC BY 4.0 |
| Northern | British English, male | about 21 MB | CC BY-SA 4.0 |

The first voice, LJ Speech (American English, female, public domain), comes with MaiPai Mini AI. The other voices are medium quality, English only, and come from the [Piper voices](https://huggingface.co/rhasspy/piper-voices) project. Alba is from the University of Edinburgh (CC BY 4.0) and Northern is from OpenSLR 83 (CC BY-SA 4.0). If you use one of them in something you share, keep its credit. How the list was chosen: Voices.

## What keeps the original voice

Short built-in phrases such as connection messages keep the original voice. They are recorded once, so they play even when the host is off. Only the robot's spoken replies change with your pick.

## If it does not work

- **The robot is not connected.** Connect it, then try again. The browser preview still works.
- **There is not enough free disk space.** Free about 50 MB and press **Download** again.
- **The download stopped.** Check your connection and press **Download** again.
- **The list is empty or shows one voice.** Install MaiPai Mini AI first. See [Install MaiPai Mini AI](local-stack.md).

Next: [Personalize your robot](personalize.md).

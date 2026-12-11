---
title: "Release notes"
type: reference
audience: user
---

# Release notes

> Independent project. Not affiliated with or endorsed by M5Stack or the original StackChan creators.

## 0.3.0 (2026-12-09)

The first release of MaiPai for StackChan: a robot that talks with an AI running on your own computer, with nothing leaving your home unless you point it there. It is one finished release, not a trail of patches. This is the list of what is in it.

### What you get

- **An AI that sets itself up.** MaiPai Mini AI downloads a small model to the host in four sizes (Tiny, Small, Medium, Large) and runs it for you. A small router picks which part of the AI answers. Or use your own model server, or MaiPai Home. See [Choose your AI](choose-a-brain.md).
- **Recent facts.** With Mini AI the robot can look up news and quick facts. It is on by default and you turn it off in **Settings**, **AI**, **Web search**.
- **A voice you pick.** Play each voice on the robot, then choose one. See [Voices](voices.md).
- **Updates you press.** The **Updates** block under **MaiPai Mini AI** lists each part with a newer version. Nothing updates by itself. See [Update Mini AI](mini-ai-updates.md).
- **A guided install.** Plug the robot in, press **Adopt** and answer one question per screen. The wizard writes the robot last. See [Getting started](getting-started.md).
- Voice with a wake word, follow-up questions and a persona text.
- Faces, a clock face, night mode and captions.
- Timers and alarms that work with the host off, named timers, reactions, a mood that grows with care and an hourly chime.
- Camera features, off until you turn them on.
- Mute, camera off and full quiet by tapping the face, and a passcode lock.
- Seven games, dances and a sway to music.
- Six languages: English, Spanish, French, German, Portuguese and Italian.
- A parent page that says in plain words what the robot is doing.
- Travel: the robot joins your private network by itself when it cannot reach your host.
- Signed updates over Wi-Fi with rollback.

### Known problems

- **Saying "stop" while the robot talks does not stop it yet.** In a test on 2026-12-07 it stopped 0 of 3 times. This is [documented](stop-words.md) and tracked as issue 1. It does not stop the robot from working otherwise; to quiet it now, use the mute tap on the face.
- Some screens, such as sound and head petting, are built and tested on a computer but not yet checked by a person on a robot. The readiness page lists each one.
- The link on a home network is plain until the encrypted link ships. Use a network you trust.
- No phone app, no online app downloads, no support for the factory ESP-NOW remote.
- Measured speed numbers for named computers and models are still to come.

### Hardware

MaiPai for StackChan targets the StackChan robot with the CoreS3 controller. If M5Stack changes a part, we note it here with the date and any change you need to make.

## Earlier versions

There are none. 0.3.0 is the first release, and there are no earlier tags.

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

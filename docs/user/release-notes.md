---
title: "Release notes"
type: reference
audience: user
---

# Release notes

> Independent project. Not affiliated with or endorsed by M5Stack or the original StackChan creators.

## 0.3.5 (2026-12-26)

This release leaves the robot one way to talk: two-way voice, over one connection. It also brings Home's safety alarm, notice nods and recorded lines to the robot.

### What is new

- **One voice path.** The whole conversation runs over one connection, with MaiPai Home or with your own AI. The older turn-by-turn path is removed, and the `duplex` setting under `[voice]` is gone.
- **Things the robot does itself still work.** Brightness, alarms, the lock, head moves and the games work on the two-way path. The robot does them and Home says the confirmation.
- **Captions and mood.** The robot shows each sentence Home says as a caption, and its face shows the mood Home names.
- **Home's safety alarm plays on the robot.** You hear a chime and Home's alarm line at a volume that cannot be too low, the ring turns amber and the head faces front.
- **A nod for a notice.** When Home sends a notice, the head nods or perks up.
- **A plain line when Home goes away.** The robot says a line Home recorded in the companion's voice when it loses Home, and another when Home is back.

### What is fixed

- **Remote access requests expire.** A waiting pairing request ends after 15 minutes and cannot be allowed after that. Pairing attempts are limited per address.
- **An alarm stops with the program.** The alarm's background work ends when the program ends.
- **Quieter logs.** A robot that disconnects in the middle of a turn leaves one plain log line.

### Good to know

- The firmware is the same as in 0.3.2 to 0.3.4. A robot already on one of them needs no new firmware.
- You cannot talk over the robot while it speaks. Say the wake word twice to interrupt it.
- The single voice path is proven by tests on a computer. It has not been checked on a real robot yet.

## 0.3.4 (2026-12-25)

This release fixes three things the robot got wrong while standing still.

### What is fixed

- **An upright robot no longer says it tipped over.** The robot checks its tilt once a minute, and one reading taken with the head tilted could count as a fall. A reading the head alone could explain now waits for a second one. A robot on its side, upside down or flat on its back still reacts at once.
- **One remark for one fall.** A robot that falls says one line about it. Before, it could say a second line asking for help.
- **Power and health show seconds after a start.** After the program starts, Home shows whether the robot is plugged in within seconds. Before, it could read "unknown" for a minute.

### Good to know

- The firmware is the same as in 0.3.2 and 0.3.3. A robot already on either needs no new firmware.
- A real lean that is close to the limit, forward or backward, can take up to a minute to be noticed.
- Two-way voice with Home is still off by default.

## 0.3.3 (2026-12-24)

This release fixes what MaiPai Home shows about a robot it runs, and makes Home the robot's AI when Home runs the program.

### What is fixed

- **Home shows the robot's firmware version.** The robot program now asks the robot for its version when it connects. Before, Home showed "firmware not reported".
- **A robot on its cable reads as plugged in.** A full battery stops charging, and the program read that as "on battery". It now keeps "plugged in" until the level falls by two points.
- **The avatar and camera link works under Home.** The robot calls a fixed port for its face picture and camera, and the program Home runs now answers on it.
- **Announcement cards say what they are.** A card starts with its kind, such as a weather warning. The same line is not shown twice within 10 minutes, and cards no longer pile up.
- **Home's AI is the default under Home.** A program that Home runs, with no AI chosen yet, now uses MaiPai Home AI. You can still pick another on the AI page.

### What is new

- **Two-way voice with Home (off by default).** With `duplex = true` under `[voice]` in `robot.toml`, the whole conversation runs over one connection to Home. The robot falls back to turn by turn when Home does not offer it.

### Good to know

- The firmware is the same as in 0.3.2. A robot already on 0.3.2 needs no new firmware.
- The card title on the robot's screen still reads "Reminder" for every kind. That needs new firmware, which is not in this release.
- The code for the other MaiPai robot was removed from this repository. It lives in that robot's own repository.

## 0.3.2 (2026-12-24)

This release fixes the program MaiPai Home runs. The 0.3.1 bundle stopped a few seconds after Home started it, so a robot added from Home never connected.

### What is fixed

- **The robot connects under MaiPai Home.** The bundle now carries Python 3.13, which the robot's encrypted link needs. With 0.3.1 the robot showed "Failed to connect" while Home restarted the program again and again.
- **No more false "I tipped over".** A robot standing upright could say it had fallen after it moved its head. The motion sensor sits in the head, and an old reading was judged against the head's new position.
- **A bundle is started before it ships.** The release steps now start the finished bundle the way Home does and wait 30 seconds for it to keep answering the robot.

### Good to know

- The firmware is the same as in 0.3.1. A robot already on 0.3.1 needs no new firmware.
- The host now needs Python 3.13 or later.

## 0.3.1 (2026-12-23)

This release is the first one MaiPai Home can download and run by itself, so a robot can be added from Home. It also brings what was built since 0.3.0.

### What is new

- **Runs under MaiPai Home.** The release now carries the program as one bundle for a Mac with Apple silicon, plus the firmware set, both in the signed list Home checks before it starts anything. Running the robot with your own AI works as before.
- **Look to wake.** Hold a look at the robot and it opens its microphone, with no wake word. It is off until you turn it on in Home, and it never fires while the microphone is muted, the camera is off or night mode is on.
- **Sleeps by itself.** The robot goes to sleep after a quiet while, even with the host off, and wakes on a touch or a look.
- **A conversation counts as care.** Talking with the robot now lifts its mood the way a pat does.
- **Why it made a sound.** The robot keeps the reason for each sound it plays by itself, and the host lists them.
- **Body language.** It looks back at a person facing it, nods when you pause mid-thought and plays the body cues Home sends with a reply.
- **Safer handling.** The head never moves while the robot is fallen, on its side, upside down or held.
- **One dashboard.** The settings pages now come from the same shared dashboard as the other MaiPai robots.

### Good to know

- Look to wake has been checked with test faces on one robot, not yet judged with a person in front of it.
- A robot on a development image keeps its development key. Move it to this release with the cable, as in [Getting started](getting-started.md).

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

0.3.0 (2026-12-09) was the first release. Its notes are above.

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

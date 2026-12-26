# Changelog

All notable changes to MaiPai for StackChan are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). No version has been released yet, so everything is under Unreleased.

What is proven on a real robot and what is proven only on a computer is on [the readiness page](docs/plan/release-readiness.md). The full feature list is [What the robot can do](docs/user/features.md).

## [Unreleased]

### Added

- Removed the old turn-by-turn voice path. One two-way voice path is left, for a unit whose brain is Home and for one with its own AI (a local two-way server on the host).
- Two-way voice with Home is the one voice path for a unit whose brain is Home: the whole conversation runs over one socket and a spoken stop still cuts the reply at once. When Home cannot take the call, the unit says one plain line (a line Home recorded in the companion's voice first) instead of using a second path. Phrases the unit answers itself (brightness, alarm, lock, head, language coach, talk games, gaze) also work on this path: the unit does them and Home says the confirmation. `[voice] duplex` is gone; Home's `voice.duplex` switch off means take-turns on the same socket.
- Follow what I react to (paired with MaiPai Home, off by default): while a television plays and nobody is talking to the robot, it can send short speech clips to Home. It stops when muted, in full quiet, locked or at night.
- Voice: a wake word, follow-up questions, a persona text, speech speed and pitch, spoken stop, mute and volume commands, and offline phrases.
- Characters: six ready-made characters (face, way of talking and voice together) that you can copy and change. Fourteen face styles, eleven of them installed on demand.
- Optional host packages: an interpreter that shows a spoken sentence translated as captions, and a language coach with lessons, flash cards and a quiz (phrases not yet checked by a native speaker).
- Faces: face styles, eye colors, weather and mood overlays, a clock face, night mode, captions, and your own picture faces.
- Swipe pages and a control sheet on the robot's screen, with a lock by passcode.
- Timers, named timers, alarms and snooze.
- Fall handling: when the robot is knocked over and stays down, its head stops moving by itself and it calls for help once (not in night mode). Not yet tried on a real unit.
- Reactions to pickup, shake, tilt and petting, a pet mood that follows care, dance on request, and seven games with saved best scores.
- Privacy controls: mute, camera off and full quiet by tapping the face, and cues that cannot be hidden when the robot listens or watches.
- Six languages, switched at run time: English, Spanish, French, German, Portuguese and Italian.
- Your own brain: any OpenAI-compatible model, a small model the host installs, or MaiPai Home.
- MaiPai Mini AI updates: the AI page lists parts with a newer version and updates them on a press, keeping the working model until the new one answers. Home shows a Mini AI chip.
- Away from home (optional, built, not yet proven on a unit): the robot is meant to join your own private network by itself when it cannot reach your host. The code is in the release images, but no unit has joined a real network with a real key yet.
- Setup and safety: a Wi-Fi setup page with an on-screen code, pairing with a code you can revoke, reset on the robot, and signed updates with rollback.
- Optional features that are off until you turn them on: camera snapshots, remote control with a cue on the robot, and find my robot.
- A host program with a settings page, the `stackchan check` command, and several robots on one host.
- A virtual robot and a playground to try everything with no hardware.
- A web flasher (not published yet; build from source works today).

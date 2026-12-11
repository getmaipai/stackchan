---
title: "Use MaiPai Home as the AI"
type: how-to
audience: user
---

# Use MaiPai Home as the AI

MaiPai Home is an optional AI. The robot is complete without it. Use it if you already run a MaiPai Home hub and want the robot to share the household's records.

## What it adds

These need MaiPai Home:

- Names for the people the camera sees, and "what is this". [Details](camera.md)
- Household-wide alerts and monitoring across rooms. [Watch](watch-and-alerts.md), [monitor](watch-the-room.md)
- Home tools such as the local API and MQTT. [Tools](home-tools.md)

The coding companion is a separate optional local package. It does not need MaiPai Home. [Coding companion](coding-companion.md)

Photos, face follow and remote control can run on your own host without Home. Room watch is coming. See [Find the robot and control it remotely](find-and-remote.md).

And the features across all of MaiPai Home:

- Face and voice recognition, so it knows each person.
- Memories: what matters is remembered from one day to the next.
- "What is this": hold something up to the camera and hear what it is.
- Content filtering and household rules, including rules for children and teens.
- Companions and personalities, each with their own character.
- Custom and cloned voices: a celebrity voice, a family member's voice or a custom one.
- Calendars, briefings and household announcements.
- Song naming and other services that need more than one room.

With your own LLM, the robot does none of these by itself.

## What changes on the robot

Nothing changes on the robot. It runs the same firmware with your own model or with Home, and the firmware has no Home code: it talks only to your host. The camera, remote control and monitoring features are opt-in in both cases, and each shows its cue on the screen.

## Turn it on

1. Open **AI** in the dashboard on the host computer and click **MaiPai Home AI** ([Choose your AI](choose-a-brain.md)).
2. Type the hub address, for example `http://192.0.2.20:3000`, and press **Save**. Prefer a file? Set `brain = "home"` and `url` under `[home]` in `robot.toml` instead.
3. Run `stackchan check`. You'll know it worked when the check lists Home as the AI and every line says ok.

![The robot's screen while it waits for MaiPai Home to approve it: crossed-out signal bars and a key.](../images/vu-pairing.png)

*The robot's screen while it waits for MaiPai Home to approve it: crossed-out signal bars and a key.*

The robot is not reflashed. Pick another AI on the same page to go back. Your timers, faces and settings stay.

![The web page with the AI choice set to MaiPai Home.](../images/brain-switch.svg)

*The web page with the AI choice set to MaiPai Home. A placeholder drawing, not a real screenshot.*

## What Home needs

MaiPai Home runs on a Mac and lists its memory sizes and disk space on its own install page. Pick the plan that matches your Mac. MaiPai Home adds features, not speed: how fast the robot answers depends on your model and hardware either way. See [Pick hardware and a model](hardware-and-models.md).


## What stays on the robot

Timers, faces and reactions work the same either way. A feature that needs a service the AI lacks hides itself.

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

First time here? [Choose your AI](choose-a-brain.md) shows the four ways, and the AI page on the host sets this one up.

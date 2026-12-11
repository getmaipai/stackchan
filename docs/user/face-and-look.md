---
title: "Change how the robot looks"
type: reference
audience: user
---

# Change how the robot looks

You can change every item here at any time. None of it needs a reflash.

## The kit face

The robot draws one face from its kit starting at boot. The character tools choose the kit recipe. Thinking uses the kit face's thinking pose. Mouth cue timing is not available yet, so older hosts receive an ignored response.

![The kit face on the robot.](../images/unit-face-big-eyes.png)

*The robot's kit face, drawn by the firmware.*

## Captions

Captions show the spoken words on the screen. They are off by default. Turn them on in the settings page on your host, or run `stackchan face set UNIT --captions on`.
The screen is small, so long answers are spoken, not shown in full on the robot.


Where the words appear: as subtitles at the bottom of the screen (the default when captions are on), in the banner row at the top,
or nowhere. Choose it under **Personalize**, **Face**, **More settings**, **Every look setting**, **Captions**. The on and off switch for captions is on **Personalize**, under **How it acts**.

## The top row

One row at the top of the screen carries messages: remote cues, "Here I am!", game scores, a lost connection and the captions. <!-- prose-lint: allow -->
The face does not move for it: the screen has a fixed top row, a face area and a subtitle area. One solid violet row shows for as long as something is controlling the robot, and says where it came from: "Remote: Settings", "Remote: Phone", "Remote: Home hub" or "Remote". It is always on and you cannot turn it off.
The control sheet has a **Status icons** switch, off by default. Off, the robot tells you it woke or is listening with a sound and the ring light instead of icons. On, small icons show the microphone, the camera and battery and Wi-Fi problems.

## The hearing and speaking icons

At the right end of the top row, a microphone shows whether the robot can hear you and a speaker shows whether it can talk. Outlined means ready. A filled microphone with sound marks means it is listening now. A speaker with moving bars means it is talking now.

A dim icon with an orange cross means it cannot. The robot cannot hear while it is muted, in full quiet, dancing, or when its listening engine or the computer link is down. It cannot talk in full quiet, with the volume at zero, or when its speaking engine is down. Fix the cause and the icon comes back by itself. The icons hide while a game, a page or a setup screen is open.

## Sleepy and sleeping

Sleepy is a robot nodding off: heavy eyes, slow blinks, no Z. Sleeping is eyes shut, a snoring mouth, a little drool and a Z.

## Clock face

The clock shows big digits or a ring. It dims at night. It keeps working if the host is off, once the host has set the time.

![The clock face with big digits, then dimmed in night mode.](../images/clock-face.svg)

*The clock face with big digits, then dimmed in night mode. A placeholder drawing, not a real screenshot.*

## Expressions

The face shows what the robot is doing. It has a listening face and a thinking face, a happy, joyful, content and wink face, and a surprised face.
It has an offline look for when it cannot reach your host, and a link screen while it pairs.

## Time zone

Pick your time zone from 31 zones, with summer time, on the settings page. The host sets the clock when the robot connects, and the clock face keeps it. A robot with no host paired still lists the zones on its own screen (swipe up from the bottom, More, Time zone).

## Night mode

Night mode dims the screen and the lights and softens the clock. Set it by hand, say "night mode", or set quiet hours on the settings page (Personalize, Quiet) so it starts by itself.

## Thinking cue

While the robot thinks, three animated dots show where the mouth is, on every style, with a quiet tone. Change it on the settings page under "While it thinks": none, a tone or a phrase.

When the battery is low the robot looks tired, not sad: half-closed eyes and a slow blink at 20 percent, more droop at 10 percent and the sleepy face at 5 percent. A cable clears it. When it goes to sleep its eyes close slowly, stay shut with a thin curved line, and open again with a stretch when it wakes.

## Scenes

<span class="planned-tag">Planned</span> Scenes are built on the host but not flashed on the robot yet.

A scene sets the whole look in one go: the face, an effect on the screen (rain, snow, balloons), the light ring and a quiet sound. There are ten: rainy day, snowy day, sunny day, bedtime, party, birthday, cozy, spooky, focus and celebrate.

The robot only shows a scene when it is told to. Your language model can ask for one with a tag at the start of a sentence, like `[scene rainy_day]`, and `[scene off]` ends it. The tag is never spoken. Home can ask for one too. The robot never picks a scene from the words it hears.

To change a scene, open the settings page, then Personalize, then Face, then More settings, then Every look setting, then Scenes. Pick a scene, change its face, effect, light, sound or how long it lasts, and press Save. "Test on the robot" shows the saved scene. "Back to the shipped scene" undoes your changes.

A scene never moves the robot, takes a picture or changes a privacy setting. Quiet hours, sleep, mute and a remote control that is in use all win over a scene, and the robot still speaks. Light ring colors from a scene need a later ring update, so for now a scene changes the face, the effect and the sound.

## Quick sliders

Swipe up from the bottom of the screen to open the control sheet. It has volume and brightness sliders. See [Swipe pages and the control sheet](swipe-pages.md). The head strip is for petting.

![The slider overlay for volume on the robot screen.](../images/quick-sliders.svg)

*The slider overlay for volume on the robot screen. A placeholder drawing, not a real screenshot.*

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

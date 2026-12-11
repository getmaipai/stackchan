---
title: "Change a setting"
type: reference
audience: user
---

# Change a setting

Settings live in three places: the `robot.toml` file, the settings page on your host and the robot itself. Wi-Fi is set on the robot's own setup screen, not on the host's page.
Changing a setting never needs a reflash.

![The on-robot settings, General page, with Volume and Brightness sliders.](../images/vu-settings-general.png)

*The on-robot settings, General page, with Volume and Brightness sliders.*

## Find a setting

The search field is in the left column, under the robot selector. On a phone it is at the top of the page. Press Cmd+K (Ctrl+K on Windows and Linux) to jump to it from anywhere. Type a plain word such as "quiet", "volume", "wifi", "name", "camera" or "update". The results open in a panel over the page. Each result is the row itself, so you can change it right there, and the page it lives on shows in gray under it. Use the Up and Down keys to move through the results and Enter to open one. Esc closes the panel and clears the field, and so does a click outside it. With no robot added yet, a result that needs a robot shows a lock and says what to do first.

![The dashboard search for "quiet": the results open in a panel over the page, with Quiet, Quiet now and Volume as rows you can change, each with its page under it.](../images/dash-leftcol-search-1280x720.png)

*Search for "quiet": each result is a real control, with no page to open first. The left column keeps the robot, the search field and the six items.*

## Face

The firmware renders one kit face. Choose a character recipe with the character controls.

## Captions (`captions`)

Shows spoken words on the screen. It is off by default. You can turn it on for any face.

## Night mode (`night_mode`)

Dims the screen and the lights, and the clock face gets softer. Quiet hours are a separate setting.

## Quiet hours

On the settings page, **Personalize**, **Quiet**: **Quiet now** keeps the robot's own sounds quiet until you turn it off. **Quiet on a schedule** does the same between two times, on the days you pick. It is off until you turn it on. Alarms and timers you set still ring, and the privacy and safety cues never stop.

In **AI**, **Web search** is on by default with MaiPai Mini AI. It sends matching recent-fact questions to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo). Turn off **Search the web for recent facts** to keep those questions at home. The page explains what is sent. This setting and the built-in tools are available only with MaiPai Mini AI; other brains keep their own clock and tools. See [Privacy](privacy.md).

In **AI**, **Smarter understanding** is on by default with MaiPai Mini AI. A small extra model (25 MB, about 160 MB of memory while it runs) works out whether you asked for a search, the time, a sum, a conversion, a countdown, a chat or a robot command. It runs on this computer and sends nothing out. If it is off, not downloaded yet, or fails, the robot falls back to plain word patterns. New installs download it with the rest; an older install shows a **Download** button and never downloads by itself.

### How to use web search

Ask a recent-fact question with phrases such as “search for ...”, “look up ...”, “google ...”, “who won ...”, “what's the news”, “latest ...”, or “current price of ...”.

## Language (`language`)

One of six languages. See `languages.md`. The robot changes at once with no file edit.

## Other keys

- `brain`: `llm` (your own LLM, the default) or `home`.
- `url`, `stt_url`, `tts_url` under `[llm]` in `robot.toml`: your model and speech addresses. A blank speech address uses the built-in engine, which also needs its model folder (`stt_model_dir`, or `tts_model`, `tts_tokens` and `tts_data_dir`). The [AI page](choose-a-brain.md) can download small speech models for you.
- `voice`: the voice to speak with.
- `thinking_cue`: dots always, plus a quiet tone by default.
- `[update] source`, `trusted_key` and `preset`: the folder, public key and build type for signed updates. There is no source or key by default.

Run `stackchan check` after any change to your addresses. Environment variables override secrets in the file.

## Open the settings page from your phone

The page is for the host computer only until you turn this on. In `robot.toml` add `lan = true` under `[settings]` and restart the host. Run `stackchan settings-token`, then open `http://<the host's address>:8051/settings?token=<the token>` on your phone once; the phone stays logged in. Anyone on your Wi-Fi who learns the token can change the robot's settings, so keep it private. The page is plain web (not encrypted) inside your home network, so do not turn this on for a network you do not trust.

## All settings at a glance

| Setting | What it does | Default |
|---|---|---|
| `brain` | Who answers: your own LLM (`llm`) or MaiPai Home (`home`) | `llm` |
| `[llm] url` | Your model's OpenAI-compatible address | blank |
| `[llm] stt_url`, `tts_url` | Your speech tools. Blank uses the built-in engines when their model folders are set | blank |
| `[home] url` | Your MaiPai Home hub address | blank |
| `language` | English, Spanish, French, German, Portuguese or Italian | English |
| `voice` | The voice the robot speaks with | built-in voice |
| `speech_speed` | How fast it talks, 0.75 to 1.5 | 1 |
| `speech_pitch` | Pitch, -12 to 12 semitones | 0 |
| `hourly_chime` | A soft tone at the top of each hour | off |
| `persona` | A short text that tells the model how to behave | none |
| `captions` | Show spoken words on screen | off |
| `night_mode`, `quiet_from`, `quiet_to` | Dim and quiet at night | off |
| `thinking_cue` | The tone while it thinks | quiet tone |
| `hourly_chime`, `idle_motion` | Small behaviors | off, on |
| `local_unmute` | Whether the robot's own face can unmute it | on |
| `[update] source` | Folder with a signed release | blank |
| `[update] trusted_key` | Public key for signed releases | blank |
| `[update] preset` | Release type: `core` or `home` | `core` |

The settings page on your host has Remote controls: beep, flash, find my robot, say something, move its head, dance, start a game and take a photo. Camera use shows a cue. Room watch is coming. Home Assistant is an optional package. See [Compare](local-vs-home.md).

## What goes on the settings page

The left column of the dashboard holds, from the top: the logo, the robot selector, the search field, the six items (**Home**, **Personalize**, **AI**, **Network**, **Control** and **System**), the language list and the sponsor line. On a phone the selector and the search field sit at the top of the page, and the six items are the bar at the bottom. The language of the dashboard itself is a list at the foot of the sidebar (on a phone, at the top of **Home**): it shows a flag and the language's own name, for example "Español". A language marked **draft** was translated by machine and no native speaker has read it yet. The choice is kept in your browser and applies at once, with no reload. It does not change the robot's language. Each page is a short list of rows. A row shows its current value on the right in gray, so you can check most things without opening them. A row with an arrow opens a page. A switch changes right there.

- **Home.** Your robots at a glance. The robot you picked is the large card at the top: its kit face, its name, whether it is online, its battery and its version. Three buttons go to Wi-Fi, Remote control and Personalize. If the robot holds no pairing key yet, a quiet line under its name says so. The one **Pair now** button sits in the Get started list below and opens a small pairing window on top of Home (see [Get started](getting-started.md), step 4). Your other robots are small cards under it with a face, a name, a dot and the battery. Tap one to make it the large card. A robot that is offline but was seen recently stays a card with a gray dot. A robot that has been offline and unseen for over 30 days moves out of sight: open **Details** at the foot of Home and look under **Previously seen**. A unit that asked to connect but is not paired shows as a **Found a robot** card with one **Pair** button. With no robot at all, Home says so and has one **Add a robot** button.

  The **Get started** list shows only while a required step is open: Pair your robot, Connect to Wi-Fi, Choose your AI and Personalize your robot. When one step is left, the list shows just that step. A ring on the large card counts the four steps. Away from home and remote control are never in the list; you find them on the Network and Control pages. When the four steps are done, the list and the ring go away, and a quiet line says to plug the next robot in with the USB-C cable; the robot then shows as an unadopted card with an **Adopt** button.
- **Personalize.** Three groups. **Who it is**: Start from, Name, Face, Colors and How it talks. **How it sounds**: Voice, Volume, Language (the robot's own language) and Wake word when you have turned that package on. **How it acts**: Screen brightness, Captions and Quiet. **Quiet** holds Quiet now and the quiet hours schedule. See [Personalize your robot](personalize.md) and [Change how the robot looks](face-and-look.md).
- **AI.** Where the robot's thinking happens. The four ways to get an AI (MaiPai Mini AI, MaiPai Home AI, your own model and Stock) are listed on the left, and the one you click shows its details on the right. See [Choose your AI](choose-a-brain.md). The listening and speaking engines are on the Speech page, and **Interpreter** and **Language coach** are there when you have turned those on. The way the robot talks is under **Personalize**, in How it talks. Open the page with `#ai`.
- **Network.** Wi-Fi, Away from home, Pair a robot, Paired robots and Run a check. **Wi-Fi** and **Away from home** are the two tabs of one page, one robot at a time. See [Use the robot away from home](use-it-anywhere.md).
- **Control.** **Privacy & Safety** comes first: Microphone off, Camera off and Lock. Under it are Remote control and Games.
- **System.** **Time** (the time zone and where the robot gets the time; see [Time](time.md)), Updates, Status, On my robot, About and Support the project. **Advanced** holds the rarer settings: Packs library, Behavior, Diagnostics, Remote access, Encrypted link and Reset, and under More settings the time zone and the clock.

### Pick a robot

The robot selector is the first control under the logo. Closed, it shows the robot you picked: a small picture of its own kit face, its name, the last five characters of its id with its address on your network, and a dot. Green means online, gray means offline and amber means found but not adopted yet. A robot that is offline and has no known address says "Not connected".

Open it to see every robot the same way. The robots that are not adopted yet follow: a robot on the USB-C cable has an **Adopt** button (**Rebuild** for a robot this computer already knows), and a unit that asked to connect shows as found. The last row is **Plug in another robot** (**Plug in a robot** before the first one). It takes you to Home, which waits for the cable. With no robot at all the selector says "No robot yet" with a gray dot. Picking a robot changes the whole dashboard to that robot.

From the keyboard, press Down or Up on the selector to open it, move with the arrow keys, Home and End, press Enter to pick and Esc to close. Typing the first letters of a name jumps to that robot.

![The left column with three robots: the selector is open and lists Kitchen, Den and Attic, a robot on the cable with Adopt, a unit that asked to connect, and Plug in another robot.](../images/dash-leftcol-open-1280x720.png)

*The robot selector, open: three robots, two that are not adopted yet, and the way to add another.*

![The left column on a phone: the robot selector and the search field at the top of the page, the six items in the bar at the bottom.](../images/dash-leftcol-one-phone.png)

*On a phone the selector and the search field sit at the top of the page.*

Older links keep working. An address from the earlier dashboard (General, Robot, AI, Safety, More, Characters or Personality) opens the new place for it. `#system/brain` and `#brain` open **AI**, and the old Control addresses of Interpreter and Language coach open the same pages under **AI**. `#general` opens Home.

![Home: the Kitchen robot is the large card, the Den is a small card, and the Get started list shows the steps still open.](../images/dash-home-desktop.png)

*Home: your robots at a glance, and what to do next.*

![Home with one robot and a Found a robot card with a Pair button.](../images/dash-home-found-desktop.png)

*A unit that asked to connect shows as Found a robot until you pair it.*

![Home with no robot: the welcome screen asks for the USB-C cable and waits for the robot.](../images/dash-welcome-light-desktop.png)

*Home with no robot yet: the welcome screen.*

![Personalize on a phone: three groups, Who it is, How it sounds and How it acts.](../images/dash-personalize-phone.png)

*Personalize on a phone.*

![Control: Microphone off, Camera off and Lock under Privacy & Safety, then Remote control and Games.](../images/dash-control-desktop.png)

*Control: the privacy switches come first.*

![AI on a phone: AI, Model and address and Speech, with six items in the bar at the bottom.](../images/dash-ai-phone.png)

*AI on a phone: the model and the speech engines in one place.*

![Time: the time zone, the time source with This computer ticked, a short list of public servers and a Test button.](../images/dash-time-desktop.png)

*Time: the default is this computer, so nothing outside your home is contacted.*

Tap a row with an arrow to open it. Tap the back arrow at the top to return. A small **i** next to a switch explains it. Changes apply to the robot at once, or the next time it connects.

- **Face** (under **Personalize**, see [Change how the robot looks](face-and-look.md)): the kit face, with a live picture. Every other look setting is behind **More settings**. The same changes work from a terminal: `stackchan face set UNIT --captions on`.
- **Language** (under **Personalize**, **How it sounds**): the language the robot speaks and shows, one of six. See [Switch the language](languages.md).
- **Remote control**: say something, look around, dance, start a game, find my robot and take a photo.

Night mode dims the screen and the lights and softens the clock. **Quiet** (Personalize, How it acts) is a separate setting: Quiet now, or a window in which the robot stays quiet.


*Colors: pick a color and the face changes at once.*

## What goes on the robot

Swipe up from the bottom of the screen for the control sheet: volume, brightness, Mute, Quiet, Lock, Apps, Games and Settings. The Settings screen has General, Network, Faces and Info tabs. See [Swipe pages and the control sheet](swipe-pages.md).

![The settings page on the host with robot status, settings, the pairing code, mute and update.](../images/web-settings.svg)

*The host's settings page: robot status, the settings tabs, the pairing code, mute and update in one place. This is a drawn picture, not a screenshot.*

## Reset the robot

Clears Wi-Fi networks, pairing and settings, after a confirmation. See [Keep the robot secure](security.md).

## More keys

- `persona`: a short text that tells the model how to behave.
- `hourly_chime`: a soft tone each hour. Quiet hours are set on the settings page (Personalize, Quiet), not in the file.
- `idle_motion`: turn the idle moves off.

![The settings page on the host with robot status, settings, the pairing code, mute and update.](../images/web-settings.svg)

*The settings page on the host with robot status, settings, the pairing code, mute and update. A placeholder drawing, not a real screenshot.*

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

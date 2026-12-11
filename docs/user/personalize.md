---
title: "Personalize your robot"
type: how-to
audience: user
---

# Personalize your robot

Open **Personalize** in the sidebar to set the robot's name, face, voice and the way it talks, all on one page in three groups. Each row shows its current value on the right. Tap a row to change it.

**Who it is**

| Row | What it does |
|---|---|
| **Start from** | Pick one of six ready-made characters, or one of your copies. A character sets the face, the voice and the way of talking together. |
| **Name** | The robot's name. Type it right in the row. |
| **Face** | The robot's face: one of the kit faces (a character's own look, or a calm face), shown as a live picture. |
| **How it talks** | The way of talking, in one short box (up to 480 characters, with a counter). Tap one of three example lines to fill the box. Shown only when your own model is the AI; MaiPai Home sets this when the robot is paired with it. The model and where it runs are under [AI](settings.md). |

**How it sounds**

| Row | What it does |
|---|---|
| **Voice** | Speaking speed, voice pitch, the list of voices with a **Test voice** button, and downloads for more voices. The listening settings are under **More settings**. See [Pick and test the robot's voice](voices.md). |
| **Volume** | How loud the robot is. A slider. |
| **Wake word** | Shown when you have turned on the [wake word maker](wake-word-maker.md). |
| **Language** | The robot's own language: what it speaks and shows. It is separate from the language of the dashboard, which you pick at the foot of the sidebar. |

**How it acts**

| Row | What it does |
|---|---|
| **Screen brightness** | How bright the robot's screen is. A slider. |
| **Captions** | A switch that shows the spoken words on the screen. |
| **Quiet** | **Quiet now**, or a schedule of hours when the robot stays quiet. Alarms and timers you set still ring. |

The rows of Language, Quiet, Volume, Screen brightness and Captions used to be on the General page, which is now **Home**.

Older links keep working: an address that starts with `#characters` or `#personality` opens Personalize.

![Personalize on a phone: three groups, Who it is, How it sounds and How it acts.](../images/dash-personalize-phone.png)

*Personalize on a phone.*

## Start from a character
A character is who your robot is: a name, a way of talking, a face and a voice, chosen together. Pick one and the robot looks, talks and sounds like it.

1. Open the settings page, go to **Personalize**, then **Start from**.
2. Each card shows the face, the name and one line about it.
3. Press **Use** on a card. The active card is marked **In use**.

Six come with the robot: Atlas, Bruno, Clover, Cosmo, Daisy and Ember. Each has its own kit face and way of talking.

![Six rows of faces, one row per character, each shown in six moods.](../images/characters.png)

*Each row is one character in six moods. The faces are the kit's own pictures.*

The six are **Signed**: you can use them and copy them, but not change them. Each one wears its own kit face.

**Use the plain robot** removes the character: the plain face, the normal voice and the persona from your settings.

## Make your own
1. On **Start from**, press **Copy** on any card. Type a short name for the copy (2 to 12 letters, digits or underscores). The page offers one made from the name.
2. The copy opens for editing. It is marked **Made at home**, and the original never changes.
3. Change what you like, then press **Save**. The page checks every change and says what is wrong if something does not fit.

You can change the name, a line about it, the language, the persona (up to 480 characters, with a counter), the kit face, the speaking speed, the voice pitch, a voice name and a wake phrase. **Delete** removes a copy of yours. A copy is kept on this computer only.

The persona is a request to the language model, not a guarantee. A character cannot turn off the lock, the child gate, the movement limits or the privacy settings. It has no setting for them.

## What the robot gets, by AI
| Part | Your own model | MaiPai Home | Hosted vendor |
|---|---|---|---|
| Kit face | Yes | Yes | Yes |
| Language on the screen | Yes | Yes | Yes |
| Persona | Sent to your model as its instructions | Home's AI uses it | Not shown, not sent |
| Speed and pitch | Yes | Home applies them | Not shown, not sent |
| Voice name | Shown when your speech engine offers more than one voice, then the robot uses the voice you pick. An unknown name keeps the default voice. With the built-in speech, the **Voice** page lists and downloads voices: [Pick and test the robot's voice](voices.md) | Home's voices (cloned ones stay in Home) | Not shown, not sent |

With a hosted vendor the page shows only the name and the face. The vendor's own persona and voice stay theirs.

## If the robot cannot show the face yet
A character's face is one kit face. The first time you use it, the host installs the face kit on the robot, then shows the face. A robot whose software is too old for the kit keeps the face it has, the card says so in one line, and the rest of the character still applies. Update the robot's software, then choose the character again.

## Wake phrases
A wake phrase needs a trained wake model. A character can name one, but without the model it does nothing. None of the six has one.

## If a file is bad
Your copies are plain files in the `characters` folder next to your settings. A file that does not pass the check is left out, and the page lists it with what is wrong and what to do. The files are checked against the same schema as the six that ship.

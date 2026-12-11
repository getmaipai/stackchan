---
title: "Stop words"
type: reference
audience: user
---

# Stop words

Open **AI**, then **Speech**, and switch on **Stop words**. It is on by default. While StackChan is talking, say one of these phrases to cut off the reply:

`stop`, `stop it`, `be quiet`, `quiet`, `shut up`, `enough`, `cancel`, `never mind`, or `hush`.

The host listens only to the robot's echo-canceled microphone audio while it speaks. A match stops the current audio and reply work, then returns the robot to idle so it waits for its wake phrase. It does not send that audio to speech recognition or keep a recording.

The keyword spotter matches phrases inside longer speech too. For example, “stop by the shop” can stop a reply. The English phrase list is the only model vocabulary verified in this version. The dashboard switch is translated in English, Spanish, French, German, Portuguese, and Italian. Stop phrases in those other languages are not yet available.

Stop words needs the host's optional `kws` extra and the pinned keyword model synced from MaiPai Home. If the host cannot load the model, it logs that stop word spotting is unavailable and says what to fix. To turn the feature off, switch **Stop words** off on the AI Speech page.

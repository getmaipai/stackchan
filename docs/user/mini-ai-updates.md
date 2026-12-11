---
title: "Update MaiPai Mini AI"
type: how-to
audience: user
---

# Update MaiPai Mini AI

Use this when the AI page says a part of MaiPai Mini AI has a newer version. Nothing updates by itself. You press the button, and your current AI keeps working until the new one is ready.

## Where to look

- On **Home**, the robot's card shows a **Mini AI** chip with the size you installed, such as **Small**. A green dot means everything is current. An amber dot says **Update available**. A blue dot shows **Updating** and the percent. A red dot says **Update failed**.
- Tap the chip. It opens **AI**, scrolled to the **Updates** block under **MaiPai Mini AI**.

## Update

1. In the **Updates** block, each part that is not current has a line: its name, the version you have and the newer one, why it matters, and how much it downloads.
2. Press **Update** on one line, or **Update all** when several parts are listed.
3. Watch the progress bar. You can press **Cancel update**. The partly downloaded files are removed.

The parts are the AI runtime, the language model, hearing, the voice and the stop-word model. A part that went missing from the folder shows up here too, and **Update** downloads it again.

## What happens, in order

1. The host downloads every new file and checks each one against its fixed checksum. Your current AI is not touched.
2. Only when every file is good, the host puts the new files in place. It keeps the old ones for now.
3. If the language model or the runtime changed, the host restarts the model on this computer and waits for it to answer. The restart happens only after you pressed **Update**, never from a check.
4. When the new model answers, the old files are removed. If it does not answer, the old files are put back and the old model starts again.
5. A new hearing, voice or stop-word model is used after you restart the host. The page says so.

## Check for updates

Press **Check for updates** to compare what is installed with the list of parts this host knows about. It makes no network request. Newer parts arrive with a new host version, so the answer is usually: "Updates come with host updates; this host's catalog has nothing newer." See [Install, update and remove the host](install-the-host.md) for host updates.

## If it fails

- "The download stopped at 40%. Your current AI still works. Try again." Check your connection and press **Update** again. Nothing was changed.
- "A downloaded file did not match its pinned checksum, so it was thrown away." The file was damaged. Press **Update** again.
- "The new version did not start, so the old one was put back." Your AI is the one you had. Try again later, and tell us if it keeps happening.

Changing the size, for example from Small to Medium, is not an update. That flow removes the old AI first and downloads the new one. See [Install MaiPai Mini AI](local-stack.md).

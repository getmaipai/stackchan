---
title: "Getting started with MaiPai for StackChan"
type: tutorial
audience: user
---

# Getting started with MaiPai for StackChan

About 20 minutes the first time. You do this once.

**First:** if your robot has been used with the factory app, read [Switch from the factory firmware, or go back](switch-from-the-factory-firmware.md). Do not force the head or arms by hand: the motors can be damaged.

## What you need

- A StackChan robot and a USB cable. New to the robot? See the [official docs](https://docs.m5stack.com/en/StackChan).
- A computer for the host program: a Mac is the tested choice (see [where the host runs](hardware-and-models.md)). Leave it on while you use the robot.
- Wi-Fi that the robot and the host share.

You do not need a language model yet. The host can install a small one for you.

## Steps

1. **Install the host.** Run `pipx install "git+https://github.com/getmaipai/stackchan#subdirectory=host"`, then `stackchan service install`. The host starts at login and restarts itself if it stops. More: [Install, update and remove the host](install-the-host.md), [Keep the host running](run-as-a-service.md). You will know it worked when `stackchan status` says everything is running.
2. **Know your AI.** You choose it inside the setup wizard in step 4 below, so there is nothing to open now. Have one thing ready: the address of a MaiPai Home hub, the address of a model server you run, or nothing yet (you can press **Choose later**). To use the small model the host installs, open `http://127.0.0.1:8051/brain` first and install it there. No terminal needed. See [Choose your AI](choose-a-brain.md).
3. **Plug the robot in.** On the host computer open `http://127.0.0.1:8051`. Home says **Plug your robot into this computer with the USB-C cable.** Use a USB-C data cable (not a charge-only one) in the back socket. The page waits and shows **Waiting for your robot...**. When the computer sees the robot, a card appears by itself: **New robot found**, with a big **Adopt** button.

   ![The welcome screen: the USB-C cable picture and the line Waiting for your robot.](../images/dash-welcome-light-desktop.png)

   *The welcome screen on a computer: plug in the cable and the page waits for the robot.*

   If the robot does not show up, press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again. No cable to this computer? Open the [web flasher](web-flasher.md) on another computer (Chrome or Edge).

4. **Set it up, then install.** Press **Adopt**. The wizard asks everything first and writes the robot last, so the robot starts already set up. One question or one action on each screen, with **Back** and **Next**. If you close it, it comes back where you stopped. Your Wi-Fi password and your Tailscale key stay in this page until the robot is written and are never saved.
   1. **Name your robot.** Type a name, or press **Suggest a name**.
   2. **Pick a character.** The face, the colors, the voice and the way of talking, with a live preview of the face.
   3. **Home Wi-Fi.** The name and the password (press **Show** to check it). The password stays on this computer and is only written to the robot. You can add a second network. **Remember my Wi-Fi password on this computer** is off unless you tick it; it is what lets a later **Rebuild** skip this screen.
   4. **Choose your AI.** Three equal choices: **MaiPai Home**, **Your own model** and **Hosted**, or **Choose later**. The screen also shows which address of this computer the robot will call. It is skipped when an AI is already set.
   5. **Away from home.** Optional. Paste a Tailscale key, or press **Skip**. The key goes into the robot while it is written. The page never shows it again.
   6. **Before you start.** Your voice and pictures stay in your home. With MaiPai Mini AI, recent-fact questions go to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo); turn that off in Settings > AI > Web search to keep them at home. Press **I understand**.
   7. **Review.** One card with a line for each answer and an **Edit** link on each. The password shows as dots. The software version is on the last line.
   8. **Install.** Press **Start**. A bar and the name of each stage show the progress: Preparing, Erasing, Writing settings, Writing software, Restarting, Connecting, Setting up and Hello. Keep the cable in. **Cancel install** stops it. Every error says what went wrong and what to do, with a picture for a missing cable, a busy port or a missing driver.

   ![The install wizard, step 3: the Wi-Fi name and password, with the line that they stay on this computer.](../images/dash-installwiz-3-wifi-800x600.png)

   *The install wizard, step 3: the Wi-Fi name and password. The password is dots until you press Show.*

   ![The install wizard, step 7: the review card with an Edit link on each line.](../images/dash-installwiz-7-review-800x600.png)

   *The install wizard, step 7: the review card. The password is dots, never the real one.*

   ![The install wizard on a phone, step 2: pick a character, with the live face.](../images/dash-installwiz-2-character-phone.png)

   *The same wizard on a phone, step 2: pick a character.*

   ![The install wizard when no cable is found: a picture of the missing cable and what to do.](../images/dash-installwiz-error-800x600.png)

   *When no cable is found the wizard says so, shows the picture and offers **Try again**.*

   **A robot this computer knows.** When the same robot is plugged in again, the card says **Found <name>** with two choices. **Rebuild** writes the current software and the saved settings again and asks only for the Wi-Fi password (not at all if you ticked Remember). **Set up again from scratch** runs every screen with empty fields and asks you to confirm before it erases the old pairing.

   ![Rebuild of a known robot: only the Wi-Fi password is asked.](../images/dash-installwiz-rebuild-800x600.png)

   *Rebuild: the saved network is shown and only its password is asked.*

   **Older way, without a cable.** If the USB cable does not work for you, open `http://127.0.0.1:8051/settings#recovery` and choose **Set up with the robot's own Wi-Fi**. The page walks you through short screens: turn on the robot, join its Wi-Fi, open its setup page, type your computer's address, wait for it, check the six digits, name it and say hello. The next part says what to do on the robot.

   **On the robot.** Turn it on. A new robot opens its own Wi-Fi named `stackchan-` and four letters or digits. It has no password. The robot's screen shows the name, the address `http://192.168.4.1` and a six-digit setup code.
   1. On your phone, join that Wi-Fi. The setup page opens by itself. If it does not, open `http://192.168.4.1`.
   2. Type the setup code from the robot's screen. Five wrong tries lock the page. You have 8 minutes.
   3. Tap your home Wi-Fi in the list and type its password.
   4. In **Home address**, type the address from the host page, port number included. The robot uses port 8765 if you leave the port out.
   5. Leave **Travel key** and **Home hub private address** empty for now. Tap **Save**. The robot says "Joining... up to 30 s", then "Saved".

   The robot has no search yet, so you type the address by hand. A typo is the most common problem. If the host does not answer, the robot says "Can't reach Home" for 3 seconds. It stays usable and tries again for up to 30 seconds. If the wizard sees nothing after 60 seconds, it shows three checks: the setup page said Saved, the Wi-Fi password is exactly right and the Home address matches. Each has a button that takes you back.

   ![The Add a robot wizard, step 4: the exact line to type in Home address and a big Copy button.](../images/dash-addwizard-4-address-light-desktop.png)

   *The Add a robot wizard, step 4: the exact line to type in Home address and a big Copy button.*

   ![The Add a robot wizard on a phone, step 3: the setup page of the robot with the four fields marked.](../images/dash-addwizard-3-setup-dark-phone.png)

   *The same wizard on a phone, step 3: the setup page of the robot with the four fields marked.*

5. **Say hello.** When the install ends, the robot restarts, joins your Wi-Fi, appears in the dashboard already paired and says hello with its new face. There are no six digits to type. The last screen shows the face and **Hello, I am <name>.** Press **Done**. Home now shows your robot, with a **Get started** list for what is left. You will know it worked when the robot shows its face and Home shows its name with a green dot.

   ![The install wizard, last screen: the robot's face and Hello, I am Buddy.](../images/dash-installwiz-hello-800x600.png)

   *The last screen: the robot says hello with the face you picked.*

   **What paired means.** A robot is paired when it holds a six-digit pairing key and this computer holds the same key. The key is what makes links to the robot signed, and it is what **Away from home** needs. A robot that connects without the key still shows on Home and works, with a quiet line under its name: "Not adopted yet. Plug it in with the USB cable." The blue **Pair now** button is in the Get started list. A unit that has only asked to connect is not a robot yet. Home shows it as **Found a robot**, with the line "This robot already has software. To set it up fully, plug it in with the USB cable." and no button. Nothing on Home appears by itself: a unit shows up only after it asked this computer.

   On the settings page, **Pair your robot** in the Get started list gets a tick only when the robot itself says it holds the pairing key and this computer holds it too. An old record on this computer does not count. If the robot says it is not paired, the row shows **Pair now**. Press it. A pairing window opens on top of the page. Look at the robot's screen, type the six digits shown there and press **Approve**. Then tap **Keep** on the robot within 60 seconds. The window ends with **Paired**, and **Cancel** says "Nothing was changed." The page says "Waiting for you to tap Keep on the robot" until the robot reports the result, and the row gets its tick. The whole exchange ends after 330 seconds; if that happens the page says "That took too long. Press Pair now to start again." If the robot already holds a pairing key, the page says so and offers **Forget pairing**, which asks you first and then erases the key on the robot and on this computer. If the robot lost its key (a full flash restore or a factory reset erases it, a normal flash does not), this computer removes its old copy of the key, keeps the robot's name and settings, and says so once. Press **Pair now**. If the robot is locked, unlock it first. If the robot is off, the row says "Robot is offline" and shows no tick.

6. **Check.** Run `stackchan check`. It tests each address and says in plain words what is wrong. You will know it worked when every line says ok.

   ![The terminal after `stackchan check`, every line marked ok.](../images/check-output.svg)

   *The terminal after `stackchan check`, every line marked ok. A placeholder drawing, not a real screenshot.*

7. **Talk.** Say the wake word, then ask a question. The face shows dots while it thinks, then it answers. If nothing happens, see [Troubleshooting](troubleshooting.md).

   ![The robot face with thinking dots.](../images/first-turn.svg)

   *The robot face with thinking dots. A placeholder drawing, not a real screenshot.*

If the light bars pulse cyan slowly <img src="../images/light-cyan.svg" alt="cyan light bars" height="22"> and you hear two rising notes, the robot needs you: it is waiting for Wi-Fi details or for the pairing code.

## First start on the robot

The first time it starts, the robot asks three things on its own screen: your language, a name for it, and how it should think. Then it says "All set!" <!-- prose-lint: allow -->

![First start, step 1: pick a language. Six buttons: English, Español, Français, Deutsch, Português and Italiano.](../images/vu-first-run-language.png)

*First start, step 1: pick a language. Six buttons: English, Español, Français, Deutsch, Português and Italiano.*

![First start, step 2: What should I be called? Six names to pick from.](../images/vu-first-run-name.png)

*First start, step 2: What should I be called? Six names to pick from.*

![First start, step 3: How should I think? Pair with MaiPai Home, or Use my own model. Both stay in your home.](../images/vu-first-run-mode.png)

*First start, step 3: How should I think? Pair with MaiPai Home, or Use my own model. Both stay in your home.*

Step 3 has four ways: **MaiPai Mini AI** (a small model this host sets up for you), **MaiPai Home AI**, **Your own model**, and **Stock**, StackChan's own software as shipped, where your conversations go to the maker's servers outside your home. Stock is planned and cannot be picked yet. You can change the route later on the [AI page](choose-a-brain.md).

## If the setup page does not open

Check that your phone is on the robot's own Wi-Fi (`stackchan-` and four characters), not on your home Wi-Fi. Then type `http://192.168.4.1` in the phone's browser. The page stays open after you save, so you can add more networks.

If you will take the robot away from home (optional, built, not yet proven on a unit), also type a one-time key for your private network in **Travel key**: see [Use the robot away from home](use-it-anywhere.md).

![The setup page with a list of networks.](../images/wifi-setup.svg)

*The setup page with a list of networks. A placeholder drawing, not a real screenshot.*

## Good to know

- `stackchan forget` removes the pairing. Use it before you give the robot away.
- With your own model, the robot adds no content filter. The model you connect decides what is said.

## Next

Take the tour in [Features](features.md), or change how the robot looks in [Settings](settings.md).

## Still need help?

Run `stackchan status` and `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

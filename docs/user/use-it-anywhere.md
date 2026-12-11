---
title: "Use the robot away from home"
type: how-to
audience: user
---

# Use the robot away from home

This is optional. The robot works fully at home without it, and nothing asks you to turn it on. It needs a free Tailscale account.

If you want it, the robot can reach your host or hub from any Wi-Fi, such as a friend's house, a hotel or the office. It joins your private network (Tailscale) by itself when it cannot reach your host. At home it never starts.

## How it works

- The robot tries your host first. If it fails 3 times in a row, it joins your private network and tries again over that route.
- You give it a one-time key on the Wi-Fi setup page. The key is never stored in a firmware image.
- Your own devices talk to each other over the private network. Your conversations stay on your machines.

## Status: built, not yet proven on a unit

The code is in the release images and the host tests pass. No robot has joined a real private network with a real key yet, so treat this page as the plan. The first real run is on the maintainers' list.

## Set it up

Open the settings page, then **Network**, then **Away from home**. That row opens a page with two tabs: **Wi-Fi** and **Away from home**. The page remembers the tab you used last. Search for "away", "tailscale", "private network" or "travel" to go straight to the tab. (The old **Robot**, **Wi-Fi** and **More**, **Network**, **Away from home** links still work.)

![The Away from home tab: one status card with a big word, one line and one button.](../images/dash-away-desktop.png)

*The Away from home tab before any key is saved.*

The tab shows one card for the robot picked at the top right. The big word is **Not set up**, **Off**, **Joining** or **On**. A line under it says what that means, and the robot's private address (it looks like `100.x.x.x`) shows when it is on. The card has one button: **Set up** the first time, **Edit** after that. Below it are **Turn off** (or **Turn on**) and **Forget key**. **Forget key** asks first, because it erases the key on the robot. You can send a new one later.

Everything else sits behind one **Details** row: the live status (key, joined, private address, route), the **Use it away** switch, this computer's address, **Test the connection** and a link to this page. The tab checks again every 10 seconds.

Each robot has its own state, so pick the robot you want to set up. A row that cannot work yet is gray with a lock, one line that says what it needs and a button that goes to the step that fixes it, for example "Needs a key on the robot first. Set up".

Before you start, install Tailscale on the computer that runs the host and sign in on that computer. Then press **Set up**. A window opens with one short screen at a time, a row of dots for the steps, **Back** and **Next**, and a **Cancel** button that always shows. **Cancel** and **Esc** tell you what was saved before you left, and the window picks up where you stopped.

1. **First, pair the robot.** This screen shows only when the robot is not paired. Pairing makes the key that protects your Tailscale key on its way to the robot. Press **Pair now**, look at the robot's screen, type the six digits shown there, press **Approve** and then tap **Keep** on the robot within 60 seconds. The key screen needs this step, and says so if you skip it.
2. **Get a key from Tailscale.** Press **Open Tailscale keys**, sign in and make one key with three choices. **One-time** works once, so nobody can reuse a copy. **Ephemeral** removes the robot from your list when it goes offline. **Tag: robot** (`tag:robot`) keeps its access small. Each choice has a **Copy** button for the text to paste in the Tailscale admin page.
3. **Paste the key here.** Paste the key into the big field, or press **Paste** to read it from your clipboard (some browsers block that, and the screen then says to press Ctrl+V or Command+V in the field). Press **Send to robot**. This computer seals the key with the pairing key it shares with the robot, so the key is safe even on a link that is not encrypted. Only a host that paired with the robot can make a seal the robot accepts, and each seal works once. The field empties before the key leaves your screen, and the host and the page never keep it. If the robot is locked, unlock it and send the key again. After 5 bad tries the robot refuses until you restart it.
4. **Your computer's address.** The screen fills in this computer's own Tailscale address and does not let you type in it. This is how the robot finds this computer when away. The page reads it locally and contacts nothing on the internet. The address saves by itself when you press **Next**, so there is no save button. The pencil lets you type another address if you need one. If this computer has no Tailscale address, the screen says so: install Tailscale here, or type the address of the computer the robot should call.
5. **Done.** The robot joins your private network, which can take a minute. The screen shows the live status (key, joined, private address, route) and a **Test** button. A plain sentence says what went wrong when the test fails.

A robot that cannot take a sealed key says so on the key screen and shows the way on the robot itself: swipe up on the robot, tap the Wi-Fi tile, then tap Change Wi-Fi to open setup, or join the Wi-Fi named `stackchan-XXXX` on your phone and open the setup page. The six-digit code is on the robot's screen. Paste the key into **Travel key (optional)** and the address into **Home hub's private address (optional)**, then press **Save**. The screen shows a small picture of that setup page, and a button for the firmware update that adds the sealed key. A robot on an encrypted link sends the key from the page the same way, with no seal.

![The Away wizard on its key screen: a big field, Paste, Send to robot, and the steps as dots.](../images/dash-away-wizard-2-desktop.png)

*The key screen. On a phone the window is a full-width sheet at the bottom of the screen.*

Then take the robot to another Wi-Fi. After 3 failed tries to reach your host, it joins your private network and the screen shows its link state. The key is erased from the robot after it joins.

An access rule keeps the robot's reach small. In your Tailscale policy, let `tag:robot` reach only the host's robot port, and nothing else. The host cannot read your policy, so check it in the admin page.

## What it contacts

Only when it joins, the robot contacts a public coordination service over an encrypted connection, so your devices can find each other. It sends no voice, snapshots or settings there. At home it contacts nothing outside your network.

## If it does not connect

Check that the host is on and signed in to Tailscale, and that the one-time key was not used before or expired. Make a new key and enter it on the setup page. Then run `stackchan check`.

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

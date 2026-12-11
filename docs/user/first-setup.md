---
title: "Set up your first robot"
type: tutorial
audience: user
---

# Set up your first robot

This takes about 5 minutes. You need the robot, its USB-C cable, and the Wi-Fi name and password of your home network. Everything stays on this computer and in your home.

## Before you start

- Use a USB-C cable that carries data. A cable that only charges will not work.
- Your Wi-Fi must have a 2.4 GHz network. The robot cannot join a 5 GHz-only network. Most home routers have both.
- Keep the robot close to the computer.

## Steps

1. Open the dashboard on this computer. The Home page says **Plug your robot into this computer with the USB-C cable**.
2. Plug the robot into this computer. The page changes by itself to **New robot found** with an **Adopt** button.
3. Press **Adopt**. The Install window opens and tells you what it will do.
4. Pick your Wi-Fi name from the list. Networks that are 5 GHz only are grayed out. If yours is not listed, press **Other network...** and type it.
5. Type the Wi-Fi password. Press **Show** to check it. It stays on this computer and is only written to the robot.
6. Type a name for your robot.
7. Press **Start**. Keep the cable plugged in. The window shows five steps: Checking the software, Writing the settings, Installing, Connecting, Hello.
8. When the robot says hello, it is set up and paired. You do not type any code.

You'll know it worked when the robot shows its face and your robot appears on Home.

## If something goes wrong

- **The list is empty.** This computer cannot list Wi-Fi networks, for example when its own Wi-Fi is off. Type the network name instead.
- **"The robot did not connect to this computer."** Check the Wi-Fi name and password, then press Try again. If the robot's screen stays blank, unplug the cable, plug it in again, and try again.
- **"The robot joined your Wi-Fi, but this computer did not accept it."** Press Try again. This installs the software again with a fresh key.
- **The robot does not show up when you plug it in.** Press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again. This sentence is still to be checked against a photo of the real robot.
- **Another program is using the cable.** Close any serial or flashing tool, then try again.

## If Adopt fails again

Three places tell the story. Read them in this order.

1. **The robot's screen.** A blank screen means the robot is waiting for software or did not start: unplug the cable, plug it in, and try again. "Setting me up..." means the robot has its settings and is waiting for this computer. A Wi-Fi message on the robot means it could not join your network.
2. **The install log.** Each install writes a short log (the last five are kept) in the lab data folder under `install-logs`, one file per try. It lists the mode, the port, the robot id, the version, the steps that were reached and the result: `ok`, `robot_not_seen` (the robot never connected), `robot_not_approved` (it connected and this computer refused it), `write_failed` (the cable or the write failed), or `canceled`. It never holds the Wi-Fi name or password, a token or a key.
3. **The refused-connection lines.** When this computer refuses a robot, the host log gets one line that starts with `StackChan connection refused`. It names the robot and the reason: unknown device id, no token, token mismatch, client id mismatch, or not approved. Token mismatch or unknown device id after an install means the install did not store this robot's record: press Try again so it installs the software again with a fresh key.

## After setup

Everything you chose can be changed later in the dashboard: the name and character under Personalize, the Wi-Fi on the robot's Wi-Fi page (swipe up on the robot, tap the Wi-Fi tile, then Change Wi-Fi), and the AI under AI.

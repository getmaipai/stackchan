---
title: "Try the virtual playground"
type: how-to
audience: user
---

# Try the virtual playground

The playground is a virtual StackChan with no hardware needed. Tap its screen, turn its 3D body and run its games, in your browser or on your computer. Nothing leaves the page.

![The playground showing the robot's face on its screen beside the 3D body and the control tabs.](../images/playground-robot.png)

*The virtual StackChan: its face on the screen, the 3D body beside it and the control tabs.*

## Open it in your browser

Open https://getmaipai.github.io/stackchan/playground/ and wait a few seconds while it loads (about 8 MB, once; your browser keeps it). The robot's screen, its 3D body and the control tabs run entirely in the page, with no server and no request to another site. Physics mode is not in the browser version.

## Or run it on your computer

You need Python 3 and a copy of this repository.


1. Open a terminal in the repository folder.
2. Build the screens once:

```bash
bash scripts/virtual-unit/build-face.sh
bash scripts/virtual-unit/build-screens.sh
```

3. Start the playground:

```bash
python3 scripts/virtual-unit/view.py 8780
```

4. Open http://127.0.0.1:8780/ in your browser. The address works only on your own computer, and nothing leaves it.

You see the robot's face. Click the screen to tap it. Drag to swipe. Swipe up from the bottom edge to open the control sheet.

## What you can do

- Press keys 1 to 8 to switch tabs: Robot, Faces, Voice, Games and dances, Scenarios and recording, Utilization, Faults and Systems.
- Pick a face in the Faces tab to see it on the screen.
- Start a game or a dance from the Games and dances tab.
- Press Record, use the robot, then press Stop and Save to replay it later.

## What it is not

It is a simulation, so sounds, speed and servo strength are close to the real robot but not exact. The browser version draws the same screens as the computer version, with 12 known differences out of 459 checks: five dance frames, four shortcut-page frames, the games wall frame, the loud-song dance and the memory walk, so those can look slightly different there. Controlling one of your real robots from the playground (Live mode) is planned and not shipped.

## If it does not start

- The view shows only the face when the screens are not built. Run the two build commands above.
- The 3D body needs an internet connection to load its drawing library. The flat screen works without one.

Every tab is described in `docs/playground/start-here.md` in the repository.

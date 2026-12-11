---
title: "Swipe pages and the control sheet"
type: reference
audience: user
---

# Swipe pages and the control sheet

The swipe pages and control sheet are built into the firmware.

The face is home. You swipe on the screen to reach other things, and the robot goes back to the face by itself. All of it runs on the robot, so it works with your own LLM, with MaiPai Home, and with no host at all. A swipe has not been tried on a real robot yet: the first check is listed in the design note.

![The control sheet on the robot, with Wi-Fi, time, battery, volume, brightness and the quick row.](../images/unit-control-sheet.png)

*The control sheet on the robot, with Wi-Fi, time, battery, volume, brightness and the quick row.*

![The Timers app on the robot, with minute presets on the left and a running timer with a progress bar and Cancel.](../images/unit-timers-app.png)

*The Timers app on the robot, with minute presets on the left and a running timer with a progress bar and Cancel.*

![The settings screen on the robot, with General, Network, Faces and Info tabs.](../images/unit-settings-general.png)

*The settings screen on the robot, with General, Network, Faces and Info tabs.*

## The swipes

| You do this | The robot does this |
|---|---|
| Swipe up from the bottom of the screen | Opens the control sheet over the lower part of the screen. |
| Swipe left or right on the face | Moves to the next page. The first page on the left shows when you swipe right; the first page on the right shows when you swipe left. |
| Swipe down | Stops talking or ends a game. On a page or the sheet it closes it. |
| Swipe from the very side edge | Changes the volume, as it always did. It never changes a page. |
| Tap above the open sheet | Closes the sheet. |

A swipe is a quick, clear move of at least a thumb's width. A slow drag, such as moving a slider, is not a swipe. A touch that only wakes a dim screen or ends a ringing timer does nothing else.

The robot returns to the face when:

- you say the wake word, or it starts to speak;
- you touch its head;
- a timer rings;
- nobody touches it for 20 seconds on a page, or 6 seconds on the sheet. You can change both times.

## The pages

You choose up to three pages on each side of the face. A page appears once. Until you choose, the clock is on the left and the Shortcuts page is on the right. The games are still on the control sheet and on the Games wall.

![The clock page.](../images/vu-clock.png)

*The clock page.*

- **Clock.** Big digits or a ring, dimmed at night. It shows a dash until the robot knows the time.
- **Timers.** Your running timers with a cancel button, and three buttons to start 1, 5 or 10 minutes.
- **Shortcuts.** Four or six big buttons. Each one makes your computer do something: start a game, switch a Home Assistant light or switch, or start a dance. A button with nothing to do, or with an action that is not available right now, is gray and does nothing. See [Shortcuts](#shortcuts).
- **Quick actions.** Four to six big buttons: find me, beep, dance, games and say hi. In full quiet the ones that make sound or move are dim, and a tap says why.
- **Dashboard.** Up to six tiles, each with a small picture, a label and a value, for example the weather or the garage door. The robot has no source for these: MaiPai Home or your own host sends them. Tiles older than an hour are dim and say how old they are.

The banner row at the top and the subtitles at the bottom stay where they are while a page shows. The weather effects pause while a page is up.

## Shortcuts

The robot draws the buttons. It does not know what they do. When you press one, it tells your computer which button it was, and your computer runs the action. The robot keeps only the button list, and your computer sends it again each time the robot connects, so a restart never loses it.

To set them up, open the robot's settings page, then **Personalize**, then search for **Shortcuts** (or open **Swipe pages** and use **Edit the Shortcuts buttons**). You can:

1. Choose 4 or 6 buttons.
2. Give each button a label (up to 12 plain characters), a color and a small picture.
3. Pick its action: **Start a game**, **Switch a Home Assistant device** (a light, switch, fan or input boolean, for example `light.kitchen`), or **Dance**.
4. Watch the preview: it draws the same grid the robot shows, with gray buttons grayed.

A Home Assistant button works only while the Home Assistant package is on in `robot.toml` (see [Home Assistant](home-assistant.md)). With it off, the button is gray. It also does not run while a child is near. Pressing the same button twice within a third of a second counts once.

If the robot has not had the update that brings the Shortcuts page, the page says "Coming with the next unit update", keeps your buttons, and sends them when the robot has the update. A robot that still has the old Games page in its saved choice moves that page to Shortcuts, in the same place.

## The control sheet

It shows volume and brightness sliders, a line with the Wi-Fi signal, the time and the battery, and one row of six buttons: Mute, Quiet, Lock, Apps, Games and Settings. The listening light switch is in Settings, on the General tab. Settings also has the Network tab (saved Wi-Fi networks; the network test is on the host), the Faces tab, and an Info tab that shows the firmware version and other details directly, with no hidden taps.

![The control sheet: volume and brightness sliders, the time, Wi-Fi and battery, and the buttons Mute, Sleep, Lock, Apps, Games and Setup.](../images/vu-control-sheet.png)

*The control sheet: volume and brightness sliders, the time, Wi-Fi and battery, and the buttons Mute, Sleep, Lock, Apps, Games and Setup.*

![The Info tab on the robot, showing firmware version, image and slot.](../images/unit-info-tab.png)

*The Info tab on the robot, showing firmware version, image and slot.*

## The Apps and Games walls

Apps and games show as big colored tiles, each with its own picture: a stopwatch for Timers, a bell for Alarms, a clock face, a bolt for Quick actions, four colors for Color Memory, a mole for Mole Pop, a grid for Tic-Tac-Toe and an arrow for Do It. Swipe for the next page; the dots are below the tiles. Only one screen shows at a time.

![The Apps wall on the robot: Timers, Alarms, Clock and Quick actions.](../images/unit-apps-wall.png)

*The Apps wall on the robot: Timers, Alarms, Clock and Quick actions.*

![The Games wall on the robot: Color Memory, Mole Pop, Tic-Tac-Toe and Do It, each with a picture and a best score.](../images/unit-games-page.png)

*The Games wall on the robot: Color Memory, Mole Pop, Tic-Tac-Toe and Do It, each with a picture and a best score.*

## The Timers app

A column of presets on the left (1, 5, 10, 15, 30, 45 and 60 minutes, and Custom) scrolls. Each running timer is a tall row with a progress bar and a big Cancel.

## Choose them on the settings page

Open the robot's settings page, then **System**, **Advanced**, **Behavior**, then **Swipe pages**. You can:

1. Add, remove and drag pages in order on each side.
2. See a picture of the screen for the face, each page and the sheet.
3. Pick what the control sheet shows (up to 2 sliders, 7 buttons and 4 status lines) and which quick actions you want.
4. Set how long a page and the sheet stay (a page: 5 to 300 seconds; the sheet: 5 to 15 seconds).
5. Press **Show on the robot** to show the page you are looking at, and **Send sample tiles** to fill the dashboard.

If the robot has not had the update that brings the pages, the page says "Coming with the next unit update", keeps your choice, and sends it when the robot has the update.

## For developers

The tools are `self.pages.status`, `self.pages.get`, `self.pages.set`, `self.page.show`, `self.page.tiles` and `self.shortcuts.set`. The choice is one text line in the robot's flash under `pages_cfg`; the dashboard tiles are saved under `page_tiles`, at most once in ten minutes. Details and the memory numbers are in the design note.

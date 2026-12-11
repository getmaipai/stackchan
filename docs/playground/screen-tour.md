# The screen tour

These are pictures of the robot's real screens, drawn by the playground.

| Screen | What it is for |
|---|---|
| The face | The robot's eyes and mouth. It shows moods, speaks and blinks. |
| ![The control sheet](../images/vu-control-sheet.png) The control sheet | Swipe up from the bottom. Volume, brightness and the quick tiles. |
| ![Settings](../images/vu-settings-general.png) Settings | Tabs on the left, a scrolling list on the right. |
| ![Timers](../images/vu-timers.png) Timers and alarms | Start a timer, see it count down. |
| ![Games](../images/vu-games.png) Games | The games wall. |
| ![The lock](../images/vu-lock-screen.png) The lock | A passcode keeps visitors out. |
| ![The end of a game](../images/vu-game-over.png) Game over | The same screen ends every game. |
| ![A question game](../images/vu-question-game.png) Question games | Riddles, trivia and 20 Questions. |
| ![An offline line](../images/vu-offline-line.png) Offline lines | With no host the robot answers with a short line and a mumble. |
| ![First run](../images/vu-first-run-language.png) First run | Language, then where the robot's brain lives. |

Every screen follows one standard: targets are about one finger wide (see [standards and the audit](dev-standards-and-audit.md)). The screens that do not yet meet it are listed in `docs/dev/screen-audit.md`.

Back: [Start here](start-here.md).

## The tabs

The controls are in Robot (power, ports, head, tools), Faces, Voice, Games and dances, Scenarios and recording, Utilization, and Faults. Press 1 to 7 to switch tabs, or use the arrow keys while a tab is focused. Links can open a tab directly: `#robot`, `#faces`, `#voice`, `#games`, `#scenarios`, `#utilization`, or `#faults`.

## Change the face

In Faces, choose a group and a face, then choose a pose or an expression. There are 12 poses. Blink runs a five-picture blink loop; Speak animates the mouth, and Idle blink adds occasional blinks. These are kit faces drawn by the firmware's parts core. The unit's own screen code still draws everything else. The kit picture only changes the screen, so it sends no command to the unit's lights or head. Choose “Unit's own face” to return to the unit's screen.

## Kit faces on the unit

The playground can show an assembled kit face on the unit's screen. The simulation installs `host/tests/golden/face-kit/kit.mpk2` as a kit asset, then sends its selected recipe through `self.character.set`. The screen shows no face until a recipe is sent. Neutral appears after about half a simulated second; the other eleven frames finish composing in the background. Emotions, speaking, listening and idle blinking select the matching frame. Privacy looks stay with the stock privacy face.

The viewer can query `GET /unit-kit` for support and current status, then send `POST /kit-face` with a recipe name or ids and palette. A separate standalone `/kitface.png` picture route remains available.

## Look and feel

The playground uses a dark device-lab layout with a fixed 3D stage, compact seven-tab control panel, and a Faces gallery with live previews. Choose Auto, Dark, or Light in the top bar; Auto follows the system setting.

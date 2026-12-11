# The playground tabs and the face review

The playground page has seven tabs, and the Faces tab is where you review the face kit. Everything runs in the browser on the virtual unit: the kit face is drawn on the 3D unit's own screen, and nothing here touches a real robot. The same page can be opened over the tailnet. See [Open the playground over the tailnet](../dev/playground-remote.md).

## The seven tabs

- Robot: connect a backend (the Simulation or a registered robot), power and ports, battery, head yaw and pitch, quick actions (lights and speech), the action toolbox and the unit's own gestures.
- Faces: the face picker and the review views, described below.
- Voice: the Talk panel, where you talk to the robot.
- Games: dances and the music dance, plus the optional physics mode.
- Scenarios: record what you do, play saved scenarios, and read the log.
- Utilization: battery, draw, memory and CPU, with a time-lapse clock speed.
- Faults: fault details and recovery messages appear in the panel where the action runs.

Press 1 to 7 to switch tabs. A tab is a hash link (`#robot`, `#faces`, and so on), so a link lands on a tab. The open tab is remembered for the session.

## The Faces tab

The picker loads the face list from the `/faces` route (the data lives in `host/tests/golden/face-kit/recipes.json`).

- Groups: Characters, Levels, Calm faces, Objects and Samples. Pick a group and a face in the two lists, or click a face card in the gallery. Characters with levels show L0 to L3 chips on the card.
- Poses: one button for each of the 12 poses (neutral, happy, thinking, surprised, sleepy, speaking, listening, muted, camera_off, quiet, error, blink).
- Expressions: the five base expressions (neutral, happy, thinking, surprised, sleepy).
- Emotions: a row of 29 emotion buttons. Some animate (angry shakes, laughing bounces, crying drops tears).
- Play all: acts out blink, happy, thinking, surprised, angry, sad, laughing, sleepy and speaking on the chosen face, 1.6 seconds each. Press Stop to end it.
- Actions: Blink, a Speak toggle (the mouth follows, with a level meter), an Idle blink toggle, and the Unit's own face button, which puts the unit's own face back on the screen.

Picking anything draws that face on the 3D unit's screen. If the kit face renderer is not built, the picker says so and the unit's own face stays on screen.

## Compare and sheet

The Compare and sheet views sit below the picker in the same tab. They draw still pictures from the `/kitface.png` route, the same one the unit's screen uses.

- Compare: two faces side by side, picked from the A and B lists, in one pose or emotion from the Show list. Swap exchanges A and B. Blink both blinks the two faces at once. Speak both runs a moving mouth on both until you press it again.
- Sheet: two kinds. "Every face, one pose or emotion" shows every face as a tile in the chosen pose or emotion, and a click on a tile puts that face on the 3D unit through the picker. "One face, every pose or emotion" shows one face across all 12 poses or all emotions.

Keys: C opens Compare, S opens sheet, and pressing the open one again closes it. The arrow keys step the Show list (left and right) and face A in Compare (up and down). Copy link writes a link with the current faces, pose or emotion and view (`#faces?a=...&b=...&spec=...&mode=...`) to the clipboard, or shows it in a box when the clipboard is not available.

Back: [Start here](start-here.md).

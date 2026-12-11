# Talk to the virtual robot

Status: works in the lab with the app track's bridge.

The Talk panel connects the playground to a throwaway virtual unit hosted by the lab app. It does not open a real robot link.

## Start a live session

1. Start the lab host with `MAIPAI_DEV_VIRTUAL=1`. Its URL is `http://127.0.0.1:9782`.
2. Start the playground with `python3 scripts/virtual-unit/view.py 8780`.
3. Open `http://127.0.0.1:8780/`.
4. Press **Start session**, then press **Hey robot** or click **Microphone** to speak.

The microphone is off until you click it. While it is open, the panel shows **LIVE MIC** and says audio is being sent to the lab host. Click Microphone again to finish an utterance. Stop the session, hide the tab, or close the page to close the microphone. Nothing is recorded or stored by this page. The speaker plays only bridge audio and uses the browser's audio context started by your Start click.

The panel shows bridge state and expressions, captions, turn latency, reported volume and privacy settings. The face uses a kit pose hook when one exists, otherwise the nearest built-in emotion. Screen taps use the unit's own touch result.

## Offline demo

Run the stand-in bridge in one terminal:

`MAIPAI_LAB_HOST=http://127.0.0.1:9783 python3 scripts/virtual-unit/fake_bridge.py --port 9783`

Run the playground in another terminal:

`MAIPAI_LAB_HOST=http://127.0.0.1:9783 python3 scripts/virtual-unit/view.py 8780`

Open the playground URL above, press **Start session**, then **Hey robot**. The stand-in sends a canned caption and a short tone.

## Not built yet

- Real kit face poses on the 3D screen, until the kit face path exists.
- Gaze.
- The browser-only site version.

Back: [index](index.md).

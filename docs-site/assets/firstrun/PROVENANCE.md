# First-run artwork provenance

Original art made for this project by `scripts/firstrun-art.py` (one script, run again to refresh: `host/.venv/bin/python scripts/firstrun-art.py`).
No third-party art. The robot body, scenes and icons are original SVG shapes in the dashboard color tokens (`docs-site/assets/site.css`).
The face, blink and robot-screen PNGs are real output of the virtual unit's renderers (the unit's own drawing code). The setup-page PNGs are the
real setup page text of patches P01 and TN03 in a headless browser. Both folders (`host/maipai_body/assets/firstrun/`, `docs-site/assets/firstrun/`)
hold the same files; `host/tests/test_firstrun_art.py` checks the hashes below.

License: AGPL-3.0, as the repository. The robot drawing is not the maker's art and carries no maker marks.

What each file is:

- `face-bigeyes-blink-1.png`: Real renderer output: the face closing (frame 1 of 3 of a blink).
- `face-bigeyes-blink-2.png`: Real renderer output: the face at its most closed (frame 2 of 3).
- `face-bigeyes-blink-3.png`: Real renderer output: the face opening again (frame 3 of 3).
- `face-bigeyes-happy.png`: Real renderer output: the happy emotion on the Big eyes face.
- `face-bigeyes-neutral.png`: Real renderer output: the Big eyes face, neutral, 320 by 240.
- `page-dark.png`: The same page with the dark tokens.
- `page-light.png`: The real setup page (patches P01 and TN03) in a headless browser, light tokens, three fields marked.
- `screen-hotspot.png`: Real renderer output (the unit's own Wi-Fi setup cover): hotspot name and address, placeholder code.
- `screen-pair-digits.png`: Real renderer output of the unit's cover screen, carrying the words the unit shows when it pairs (placeholder digits). The unit's own pairing line is a message, not a separate screen; the cover is the nearest real drawing.
- `step-1-power-on.svg`: Power on: plug the robot in. Drawn art; the robot screen inside it is a real render.
- `step-2-hotspot-screen.svg`: Join its Wi-Fi: the robot's screen shows its name and code. Drawn art; the robot screen inside it is a real render.
- `step-3-setup-page.svg`: The robot's setup page: Wi-Fi name, password, Home address. Drawn art; the robot screen inside it is a real render.
- `step-4-find-robot.svg`: Find robot: the radar. Drawn art; the robot screen inside it is a real render.
- `step-5-pair-digits.svg`: Pair: six digits, then Keep. Drawn art; the robot screen inside it is a real render.
- `step-6-happy.svg`: The first happy moment. Drawn art; the robot screen inside it is a real render.
- `icon-power.svg`, `icon-wifi.svg`, `icon-pair.svg`: Power on, Join its Wi-Fi, Pair (64 by 64, accent color).
- `hero-light.svg/png`, `hero-dark.svg/png`: the robot with the Big eyes face on a light and a dark panel.
- `hero-body-light.svg`, `hero-body-dark.svg`: the same robot with an empty screen; `hero-blink.css` stacks the three blink frames on it.
- Drawn, not rendered: the Keep button and the browser window in step 5 (the renderer does not draw them); the robot body.

sha256 lines:

```
66fa493325ec26f65009dc17f2e14d3d36d88f9ed1b821b19d4820d76a21ab37  face-bigeyes-blink-1.png
49289832e3f10724faf2928949b7c0e1f5ae715767bc5ce7ea9f56cca60d0b9c  face-bigeyes-blink-2.png
416f9b471fab4bc10669a8f5fe268fe9128d206ade08203dde890dc5b12fb43b  face-bigeyes-blink-3.png
43b8174e8524cf6edac5379c774170afe6bd7073cdd291ca17d7e67cf9fda810  face-bigeyes-happy.png
f61c76ce5976519a7024624243ef5e51515d9a1ba6f43c4f8f83603af2561c8b  face-bigeyes-neutral.png
3db9a14bd12ff3aa61be92e8571caf041582949efde15ac9b75cd227fc235135  hero-blink.css
cf3c14ba627c1617c91b177e679e3a36d4d9e7ef9943bd72f0f1ed085c877214  hero-body-dark.svg
ef25d4b5f4209680cdadc477a83b98ac4f921d6c5a7e0816998416ee7f6d22a6  hero-body-light.svg
a5e3c6990b5615b22507116fe4aa233e47502dfd5fe74428bc350409235e10d0  hero-dark.png
668551ff872c0c478859bf8ab987f99e44f986419c810e78142b4eae7f8e55e5  hero-dark.svg
27960324253d8a6b117de03de97c5c975a98eeef5aa07717ff4ef7b7cd2e0552  hero-light.png
3154ced3b63b379f0369d6192b555a15fefe342587c86a391fed14cc495adc6b  hero-light.svg
4261a1a77dff24905d26c865ac91e2e9708252369829596e14ab245831061a84  icon-pair.svg
3eef2640b828f528ba11b803fd2210cc78a68fa6e9b73133add01520eec89ecd  icon-power.svg
52b5955399f1bd7aa9344b2799d5bcefae7c7bdf8b15dbb18ab82541e17cc4f9  icon-wifi.svg
0d2e3190558edcf1dba96b0e305abad27cc6f09b0d7778e3dd4e288778e23129  page-dark.png
07158f346e3e9ed6c63693d29c5249e746a21c1090606b0145005780156a45e3  page-light.png
88dbd35fc2d41a73743290728c8e45ca8860bfa49ad88cc4b264fcc909bf66b6  screen-hotspot.png
1c50b13deda03e03e914bb12152231d90bb15e7e7716e7c12642d54e87926946  screen-pair-digits.png
34d27888d307fe0e0b91057ab3c8af52b698eb7c257edcb8e3da3695e101fe93  step-1-power-on.svg
c92e087d1c24e57f7daef59caa853cae6a5e91add69b4c883c109f5196bb7d7c  step-2-hotspot-screen.svg
21972e770a8417fc1bd44f2bcb4b82cd99e61a2e4d41a075767dadd55bc6c298  step-3-setup-page.svg
ab60d51f2a9714ec5f377ab4dd2760106f9a1a200607cfd5030af0108e61609d  step-4-find-robot.svg
d7388189a6415bb0b3ee9bc67180e94482a93caff3d100fcbe42a18cc334f31e  step-5-pair-digits.svg
004ea16131adcae56eb68b4b8c886218deb9d9cb0849807753fb588537107ff9  step-6-happy.svg
```

# Welcome and Add a robot pictures (drawn for this project; the icons and the other first-run art are in PROVENANCE.md)

These pictures are drawn on the welcome screen and in the Add a robot wizard of the dashboard.
These pictures are fixed files. When one changes, update its sha256 line below.
`host/tests/test_welcome.py` fails when a file and its line here disagree.

Where each picture comes from:

- `robot-hero.svg` and `robot-happy.svg`: the face is a real render of the unit's kit face, emotions neutral and happy, drawn once and kept as fixed pictures. The frame around the screen is drawn by hand.

Text inside `step-setup.svg` repeats the names on the robot's own setup page (Setup code, Network, Password, Home address, Save), which are English on every robot.

sha256 lines:

```
52d87d9dadf3c8e13625d66c82aa5106bd8f69e767c3e7f6ddcd03ed4969d7d2  robot-hero.svg
c38765561c42e1e9285cbf0a031fb187933d1c192768d82be8ecf319fc8e0888  robot-happy.svg
12b7a7597916dcf4b9c0ac479529389d85ee0ce801b5e5838ef875966c30d476  step-power.svg
0385f8f51c816bace4bee04ac1737966ba6ad5ec6e1f4aa614c0294f852a3397  step-wifi.svg
90fa87fb73e0a245f67c3f173b8196f5b33e146a4b56adfe27796420dc64a5fa  step-setup.svg
6c0d01476e312c70fdccd3dee20e99e504aad37fb2221fc53c6653ca440c1da3  step-computer.svg
```

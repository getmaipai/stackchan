# MaiPai for StackChan: the playground

The playground is a virtual StackChan. It draws the robot's real screens, moves a 3D body, runs its dances and games, and answers the same tool calls the real robot answers. You need no robot to use it. It is a simulation: nothing you do here touches a real robot unless you pick Live mode.

## For users

The controls use eight tabs: Robot, Faces, Voice, Games and dances, Scenarios and recording, Utilization, Faults, and Systems. Keys 1 to 8 switch tabs; links use `#robot`, `#faces`, `#voice`, `#games`, `#scenarios`, `#utilization`, `#faults`, and `#systems`.

- [Start here](start-here.md): what it is, what it is not, and three ways to use it.
- [The Systems tab](systems-tab.md): one card per system, same names and order as the developer docs.
- [The screen tour](screen-tour.md): every screen the robot has, with a picture.
- [The 3D robot](the-3d-robot.md): turn it, look inside, change its power, plug in a cable.
- [Scenarios and recording](scenarios-and-recording.md)
- [The utilization panel](utilization.md)
- [Keyboard and mouse cheat sheet](keyboard-and-mouse.md)
- [Talk to the virtual robot](talk-to-the-virtual-robot.md) (works in the lab with the app track's bridge)
- [Live mode and safety](live-mode-and-safety.md) (planned)
- [Dances and the light show](dances-and-lights.md)
- [Games and sounds](games-and-sounds.md)
- [Languages](languages.md)
- [Faults: what the robot does when its host is away](faults.md)
- [Troubleshooting](troubleshooting.md)

## For developers

- [Architecture](dev-architecture.md): the pieces of the virtual unit.
- [How the real firmware code is reused](dev-reuse-of-firmware.md): the overlay tree, the tree stamp, the skip list.
- [Tools, scenarios and goldens](dev-tools-and-goldens.md): adding a tool, a screen, a scenario.
- [Standards and the audit](dev-standards-and-audit.md): the screen standard in millimeters.
- [Test suites and rigs](dev-tests-and-rigs.md): the fast and full suites, the end-to-end, fleet, chaos and fuzz rigs.
- [Assets, memory and sounds](dev-assets-and-memory.md): the installed set, the memory model, the game sounds.
- [How to measure a game](../dev/measure-a-game.md): the numbers and pass rules every game is gated on.

**Other sections:** [User guide](../user/index.md) · [Developers](../dev/index.md)

MaiPai for StackChan is an independent project. It is not affiliated with, endorsed by or sponsored by M5Stack. StackChan and M5Stack are trademarks of their owners.

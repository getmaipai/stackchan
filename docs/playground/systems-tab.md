# The Systems tab

The Systems tab lists the robot's 24 systems, in the same order and with the same names as [the developer systems pages](../dev/systems/index.md) and the test plan. Press 8 or open `#systems`.

Each card shows:

- **State** on StackChan: built, designed, reserved or index row.
- **Switch**: the build option that turns the system on or off.
- **Budget**: the system's memory and CPU budget, or "not measured yet".
- **Simulator**: whether the virtual unit answers this system's tools. A system without a simulator says so in plain words. The unit tests and the bench still cover it.
- **Components**: each part, with its state and whether the virtual unit simulates it.
- **Last events**: the last three tool calls the unit answered for this system, with the fake clock time.

An index row is a system whose components are not yet written in the manifest. It has nothing to show until they are.

The list is generated from `docs/design/foundation/systems.json` by `scripts/gen-systems.py`; the card contents come from the running unit. Back: [index](index.md).

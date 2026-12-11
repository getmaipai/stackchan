# Systems

Generated from `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. The playground Systems page, the diagram and the test plan use this same list and order.

| # | System | Layer | State | Components | Built with tests | Test files |
|---|---|---|---|---|---|---|
| 1 | [Events and logging](bus.md) | 1 | designed | 5 | 4 of 4 | 8 |
| 2 | [Safeguards](guard.md) | 1 | designed | 7 | 3 of 3 | 8 |
| 3 | [Storage](store.md) | 1 | designed | 5 | 4 of 4 | 8 |
| 4 | [Power](power.md) | 1 | built | 6 | 6 of 6 | 7 |
| 5 | [Network](net.md) | 1 | designed | 6 | 4 of 5 | 5 |
| 6 | [Link to the host](link.md) | 1 | built | 6 | 4 of 6 | 10 |
| 7 | [Identity and pairing](ident.md) | 1 | built | 4 | 4 of 4 | 11 |
| 8 | [Updater](update.md) | 1 | built | 8 | 6 of 8 | 14 |
| 9 | [Diagnostics](diag.md) | 1 | built | 3 | 3 of 3 | 4 |
| 10 | [Display and touch](screen.md) | 1 | built | 9 | 9 of 9 | 14 |
| 11 | [Lights](lights.md) | 1 | designed | 4 | 3 of 3 | 7 |
| 12 | [Base link](baselink.md) | 1 | reserved | 2 | none built | 0 |
| 13 | [Hearing](hear.md) | 2 | designed | 5 | 1 of 4 | 1 |
| 14 | [Speech](speech.md) | 2 | built | 9 | 9 of 9 | 15 |
| 15 | [Turn state](turn.md) | 2 | designed | 3 | 2 of 2 | 6 |
| 16 | [Motion](motion.md) | 3 | reserved | 4 | 2 of 2 | 5 |
| 17 | [Body sense](sense.md) | 3 | reserved | 6 | 4 of 4 | 7 |
| 18 | [Timers](timers.md) | 3 | built | 3 | 3 of 3 | 4 |
| 19 | [Animation](anim.md) | 4 | designed | 21 | 18 of 18 | 57 |
| 20 | [Character](character.md) | 4 | idea | 5 | 3 of 3 | 6 |
| 21 | [Vision](vision.md) | 5 | built | 7 | 7 of 7 | 22 |
| 22 | [Games](games.md) | 5 | built | 12 | 12 of 12 | 23 |
| 23 | [Dance and music](dance.md) | 5 | built | 4 | 4 of 4 | 8 |
| 24 | [Extra faces and overlays](looks.md) | 5 | built | 4 | 4 of 4 | 8 |

A system marked `index row` has no components in the manifest yet, so its test coverage reads `none built`. That is a gap to close, not a pass.


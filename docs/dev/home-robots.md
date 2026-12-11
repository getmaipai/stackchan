# How a robot appears on Home

Home lists the units that have an approved record in the host's pairing file (`PairingStore.paired_devices()`: the old token pairing or the six-digit key pairing). Nothing is discovered by itself.

A unit that connects without an approved record is only a pending request. The voice server calls `PairingStore.request()` and closes the socket, so it never holds a session. It is never a robot card.

| What the host knows | What Home shows |
| --- | --- |
| Approved record, connected | A robot card, the hero when selected. |
| Approved record, offline, seen in the last 30 days | A card with the Offline dot. |
| Approved record, offline, last seen over 30 days ago | Closed under Details, Previously seen. Never a hero or a card. |
| Pending request (`PairingStore.pending()`) or a six-digit exchange that waits, no approved record | An unadopted Found a robot card with the hint to plug it in with the USB cable and no button. |
| None of these | An empty state with one Add a robot button. |

The found list is `GET /api/stackchan/pairings/found` (local admin only). `SettingsBackend.found()` joins `PairingStore.pending()` and `waiting_exchanges()` of the voice server (`pair_exchange.pairing`) and drops every approved id. A request lives 10 minutes (`PENDING_TTL`). The name comes from the unit's hello when the host has it; today it is empty, so the card shows the last five characters of the id.

## Last seen

The pairing record's `last_seen` is set when the record is approved. The settings page therefore also keeps the last time it saw each unit online in `last-online.json` beside the unit settings (written at most once an hour per unit), and `units[].last_seen` is the later of the two. An online robot is never hidden, whatever its record says.

## Paired means the key

The Home card stays for any approved and connected robot. In Get started and the ring, "paired" means the key pairing: the unit says it holds a key and this host holds K (`UnitExtras.pairing_state`, state `paired`). The signed plain-link proof, the sealed key and Away from home depend on it. A connected robot without the key shows a quiet notice under its name, with no button. The one primary (blue) Pair now is the Get started step; it opens `pairWizard` (`settings_ui_wizard.py`) on Home, without leaving the page. The wizard asks the robot to start, takes the six digits, waits for Keep, says Paired and refreshes Home. The Away wizard's step 0 and the Network pair page button use the same `pairStep`. The word "approved" is never shown to a person; it stays in code and in this folder.

## Get started

Only the required steps are listed and counted: pair, Wi-Fi, brain, personalize. The steps `robot`, `remote` and `away` stay in `GET_STARTED` as optional, for the links that use them, and never show on Home. With one open step the list shows just that step. When none is open, the list and the ring go away and Home shows a quiet line to plug the next robot in with the USB-C cable. A robot on the cable appears as an unadopted card with Adopt (Rebuild for a robot this computer knows): `settings_ui_p_usb.py`, fed by `GET /api/stackchan/install/watch`.

Tests: `host/tests/test_home_rules.py` (fake units in `settings_sim.build`: `approved`, `found`, `last_seen`, `brain`), `test_home_cards.py`, `test_pair_truth.py`.

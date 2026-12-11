# Recovery paths: the old ways to set up a robot

Since USB first (slice 1, 2026-11-20) the dashboard has one way to add a robot: plug it into this computer with the USB-C cable, and Home shows an unadopted card with **Adopt** (or **Rebuild** for a robot this computer already knows). See [install-wizard](../design/install-wizard.md), "USB first".

The two older ways are not in the menu, not on Home and not in the search. Their code and routes stay, because a person whose cable or computer cannot do USB still needs them. They live behind one hidden page:

| Address | What it lists |
| --- | --- |
| `http://<this computer>:<port>/settings#recovery` | **Set up with the robot's own Wi-Fi**: opens the hotspot Add a robot wizard (eight steps, six digits, `settings_ui_p_addrobot.py`, `addRobot({fresh:true})`). **Open the install page**: a link to `/install` (route 2, `install_page.py`, for a robot on a cable of another computer). |

## How the page is hidden

- `HIDDEN_PAGES = ("recovery",)` in `settings_ui_shell.py`. `resolveRoute` (in the page and in `resolve_route`) accepts these names, so the address bar keeps `#recovery`. Any other unknown name still lands on Home.
- It is not in `NAV`, `FRONT` or the search table `SET`, so no menu entry, bottom bar item or search hit leads to it.
- `recoveryPage` is in `settings_ui_p_usb.py`. It has a back button to Home. It is not locked while no robot exists.
- Nothing links to it from the page. Say the address in a support answer.

## What stays and what went

- Kept: `addRobot()` and its eight steps, `/install`, `/install/manifest.json`, `network/pair` (the six-digit page for a robot that is already adopted), and every route behind them.
- Removed from the page: the welcome button "Add your robot", "I already set up my robot", the top-bar "Add a robot" entry, the dashed "Add a robot" card, the "Set up another robot" row, the pair button on the pending robot card.
- A pending network robot (`GET /api/stackchan/pairings/found`) is an unadopted card with the hint "This robot already has software. To set it up fully, plug it in with the USB cable." and no digit button.

## Tests

`host/tests/test_usb_home.py` checks that the removed texts are gone from the page code, that `recovery` is not in `NAV` and that the page lists both paths.

# First run, step by step: the path of a brand-new customer

This is the path as it is built today, with what each screen says and the gaps marked **GAP**. Section 0 is the current USB path; sections 1 to 4 are the older hotspot path. The host has no robot (an empty data folder). The robot is factory reset and runs the shipped image.

## 0. The path today: plug in, answer the wizard, install

Since the install wizard (slug `wizard`, 2026-11-20) the first run is one cable and one wizard. Sections 1 to 4 below are the older hotspot way, kept behind `#recovery` ([recovery paths](recovery-paths.md)). Design: [install wizard](../design/install-wizard.md). Code: `host/maipai_body/settings_ui_p_installwiz.py` (page code and styles), `settings_ui_p_usb.py` (the Home cards that open it), `install_flash.py` (the install service it calls). Tests: `host/tests/test_install_wizard_ui.py`. The stand-in service for the tests and the screenshots is `settings_sim.SimInstall` (run it with `settings_sim.py --usb-demo new` or `known`).

Home waits for the cable (`GET install/watch` once a second). A robot on the cable becomes a card: **New robot found** with **Adopt**, or **Found <name>** with **Rebuild** and **Set up again from scratch**. Each opens `installWizard({mode, robot, port})`, the shared full-screen `wizard()`. The watch pauses while the wizard is open. The state lives in the module object `IW`, so a closed wizard resumes; the Wi-Fi passwords and the Tailscale key stay in that object only (never in storage, the address or a field that is drawn again). The pictures are `assets/install/*.svg`, embedded as data URIs.

| Step | Title | What it asks | Goes into the install call |
|---|---|---|---|
| 1 | Name your robot | 1 to 20 characters, **Suggest a name** | `name`, and `name_index` (0 to 6: Astro, Clover, Ember, Nova, Pippa, Rover, StackChan; any other name is 6) |
| 2 | Pick a character | The Start from cards with the kit's picture of each face; the six shipped characters are embedded, the live list (with copies) replaces them when a robot is known | `character`, `lang` (`en` or `es`: the nearest of the two) |
| 3 | Home Wi-Fi | Name, password (Show), an optional second network, **Remember my Wi-Fi password on this computer** (off) | `ssid`, `password`, `ssid2`, `password2`, `remember_wifi` (always a boolean). Checks like the robot's record: name 1 to 32 bytes, password 8 to 63 or empty |
| 4 | Choose your AI | The shared `brainSteps` (skipped when a brain is set) and the read-only line **This computer: <address>** | `route`: 0 Home, 1 own, 2 set up for me (also for Choose later), 3 hosted |
| 5 | Away from home | Optional key (starts with `tskey-`) and this computer's Tailscale address (100.x.x.x, shown once a key is typed), **Skip** | `tskey`, `hub` (both or neither) |
| 6 | Before you start | The privacy screen the robot's own first run would show (**Private by design**), **I understand**. Needed because `finish=1` skips the robot's screens | none |
| 7 | Review | One card, an **Edit** link per line, the password as dots, the key as "A key is set", the release line from `GET install/release` ("Version x" or "Version x, Development build") | none |
| 8 | Install | Port auto-detect (`GET install/ports`, or the watch port), **Start**, the stage names and a bar from `GET install/flash/<job>`, **Cancel install**, then Hello and **Done** | `mode` (`new`, `rebuild`, `scratch`), `port`, `device_id` (rebuild, scratch), `confirm_erase` (scratch, after a confirm) |

Rebuild skips steps 1, 2 and 4 (the saved record from `GET install/records` is used), shows the saved network names and asks only for the passwords. It skips the Wi-Fi step when the host remembers the password, and it shows step 5 only when the record had Away turned on (the host needs the key again, or `away: false`). **Set up again from scratch** runs every step with empty fields. The key names above are the ones `FlashService.start` reads (`tskey` and `hub`). After Hello the page saves the host side of the choices (the unit name and the character, through `characters/<unit>/use`); the job only writes the robot.

Errors come from the job or from a refused start as `{message, fix}`. The job gives no error code, so the page picks the picture from the message (`iwKind`): no port or cable out shows the no cable picture, a busy port the busy picture, a permission error the driver picture, "did not answer in flashing mode" or "did not tell this computer who it is" the hold-reset picture. A failed write shows **Try again**. `finish_failed` ("The robot did not finish setting up") shows **Try again** that starts a Rebuild of the same robot. A 404 from any route is one plain line ("The installer did not answer. Restart the host, then press Try again."), never a blank screen.

![The install wizard, step 1: name your robot.](../images/dash-installwiz-1-name-800x600.png)

*Step 1: name your robot.*

![The install wizard, step 2: pick a character with the live face.](../images/dash-installwiz-2-character-800x600.png)

*Step 2: pick a character. The face above the cards is the live preview.*

![The install wizard, step 3: the home Wi-Fi.](../images/dash-installwiz-3-wifi-800x600.png)

*Step 3: the home Wi-Fi. The password is dots until Show is pressed.*

![The install wizard, step 4: choose your AI, with the address of this computer.](../images/dash-installwiz-4-brain-800x600.png)

*Step 4: choose your AI. The last line is the read-only address of this computer.*

![The install wizard, step 5: away from home, optional.](../images/dash-installwiz-5-away-800x600.png)

*Step 5: away from home. Optional; the key box is always empty.*

![The install wizard, step 6: before you start.](../images/dash-installwiz-6-privacy-800x600.png)

*Step 6: before you start.*

![The install wizard, step 7: review.](../images/dash-installwiz-7-review-800x600.png)

*Step 7: review.*

![The install wizard, step 8: ready to install.](../images/dash-installwiz-8-install-800x600.png)

*Step 8: ready to install, with the cable picture and the detected robot.*

![The install wizard while it writes the robot: stage name and bar.](../images/dash-installwiz-run-800x600.png)

*Step 8 while it writes the robot: the stage name, the percent and Cancel install.*

![The install wizard after an error: the no cable picture, the message and the fix.](../images/dash-installwiz-error-800x600.png)

*An error: the message, the fix and the matching picture.*

![The install wizard at the end: the robot's face and Hello, I am Buddy.](../images/dash-installwiz-hello-800x600.png)

*The end: the robot says hello with its new face; Done goes to Home with the robot selected.*

![The install wizard on a phone, the review screen.](../images/dash-installwiz-7-review-phone.png)

*The same wizard on a phone (the review screen).*

Redraw the pictures with `host/.venv/bin/python scripts/make-dashboard-shots.py installwiz`.

## 1. Home, with no robot

Since USB first (2026-11-20) Home with no robot is the USB welcome (`host/maipai_body/settings_ui_p_usb.py`): the headline "Plug your robot into this computer with the USB-C cable.", the cable picture and "Waiting for your robot...". A robot on the cable becomes an unadopted card with **Adopt**. Everything below is the older hotspot way: it is no longer on Home, and opens from the hidden `#recovery` page ([recovery paths](recovery-paths.md)). Its welcome screen looked like this (the code moved to `settings_ui_p_addrobot.py`'s wizard only):

- The StackChan logo (the org brand art in `assets/brand`, the light file in the light theme and the dark file in the dark theme).
- Headline: **Let's set up your StackChan**. One sentence under it: "Takes about three minutes. Everything stays in your home."
- A picture of the robot: a real render of the Big eyes face (`assets/firstrun/robot-hero.svg`) that blinks now and then. The blink is a CSS animation and `prefers-reduced-motion` turns it off.
- One big blue button: **Add your robot**. It opens the wizard (step 3 below). Under it a quiet link, **I already set up my robot**, opens the Network pair page.
- Three cards with an icon each: 1 Power on, 2 Join its Wi-Fi, 3 Pair.
- The address card: **Your computer's address for the robot**. The value is the LAN IPv4 of this computer and the port the host listens on, for example `192.0.2.10:8765`, with a **Copy** button. When the computer's name is known, a second line follows after **or**, for example `studio.local:8765`.
- A privacy line at the bottom: "No cloud. No account."
- A computer with no network address says: "This computer has no network address. Connect it to your home network, then reload." and shows no value. The button stays.

Where the address comes from: `host_lan_address` and `host_name` in `/api/stackchan/settings` (`host/maipai_body/host_address.py`). The IPv4 is found with a UDP connect to a TEST-NET address, which sends nothing. If that fails, the text of `ifconfig` (or `ip -4 addr`) is read. The loopback address is never shown. The port is `MAIPAI_XIAOZHI_PORT`, or 8765.

Copy uses the browser clipboard. If the browser blocks it, the address is selected and the card says: "Copy was blocked. The address is selected: press Ctrl+C or Command+C."

## 2. The robot: hotspot and setup page

1. The robot opens a hotspot named `stackchan-XXXX` (four characters, different on each robot). It has no password.
2. The robot's screen says: Wi-Fi setup, `stackchan-XXXX`, `http://192.168.4.1`, and a six-digit setup code.
3. The phone joins that Wi-Fi. The setup page opens by itself, or the person types `http://192.168.4.1`.
4. The page has these fields: **Setup code** (six digits; five wrong tries lock the window; the window lasts 8 minutes), the nearby networks (tap one), **Password**, **Home address**, **Travel key** (optional) and **Home hub private address** (optional).
5. **Home address** takes `host`, `host:port` or `ws://host:port`. The default port is 8765. The person types the address from the host card.
6. After **Save** the page says "Joining... up to 30 s", then "Saved".
7. If the host does not answer, the robot says "Can't reach Home" for 3 seconds, stays usable and retries for up to 30 seconds.
8. Then the robot's own first-run screens: language, name, AI, privacy, All set, What now.

## 3. The wizard: Add a robot

Opened from the welcome button, from a **Found a robot** card (at step 6) or from the hidden **Recovery** page (`#recovery`, from the start). It is the shared `wizard()` of `settings_ui_wizard.py` in its `full` variant: the dialog fills the window, one question per screen, a progress line, large type and one picture per step. Every screen has Back and Next, and Cancel sits at the top. A closed wizard resumes where it stopped (`ADDST` in the page); the Recovery page entry starts over. The words on screen are plain: no technical term is left except the names the robot's own page shows in English (Setup code, Network, Password, Home address, Save).

| Step | Title | What it says and does |
|---|---|---|
| 1 | Turn on your robot | The robot with a power symbol. A new robot opens its own Wi-Fi and shows its name. |
| 2 | Join its Wi-Fi | The robot with a Wi-Fi symbol. On the phone, join the network that starts with stackchan. No password. |
| 3 | Open its setup page | A phone showing the setup page with the four fields marked. Fill in Setup code, Network, Password and Home address, leave the other boxes empty, tap Save. If the page does not open by itself, type the address from the robot's screen. |
| 4 | Type your computer's address | The exact line to type in Home address, in large type, with one big **Copy** button. The name form follows as a second choice. If the browser blocks Copy, the address is selected and the card says to press Ctrl+C or Command+C. |
| 5 | Waiting for your robot | A radar that sweeps while nothing answers (`/api/stackchan/pairings/found` and the robot list, every 2 seconds) and turns into the robot's face when one is found. The text under it is a live region ("Looking for your robot...", then "Found your robot."). A countdown names the robot's 8 minute setup window. After 60 seconds three checks appear as checkmarks (the setup page said Saved; the Wi-Fi password is exactly right; the Home address matches) with buttons that go back to the setup page, the address or the start. A robot the host already knows skips step 6. |
| 6 | Check the six digits | The robot shows six digits. Type them and press **Approve**; a countdown ring then counts 60 seconds with "Tap Keep on the robot". The ring is a timer with a spoken label. A wrong code says so and the fix button puts the cursor back; a robot that does not confirm says so and the fix button is Try again. A robot the host already knows uses the shared Pair now box. |
| 7 | Name your robot | One field (the same name save as Personalize) and the **Start from** picker of the ready-made looks (the same cards as Personalize). An empty name has a **Suggest a name** button. |
| 8 | Your robot is ready | The robot's face greets in the look that was picked: "Hello, I am <name>." Calm, no confetti. **Done** shows the robot on Home, with **Get started** for the rest. |

Every error carries a fix button (`{error, fix:{label, go}}` from a step's `valid` or `next`; `ctx.err(message, fix)` for errors that come later). The pictures are in `host/maipai_body/assets/firstrun/` (provenance in `PROVENANCE.md` there), served at `/assets/firstrun/<name>.svg` and drawn inline so they take the dashboard colors. Screenshots: `docs/images/dash-welcome-*` and `docs/images/dash-addwizard-*` (`python3 scripts/make-dashboard-shots.py welcome addwizard`).

## 4. Pairing, then Get started

After Done, Home shows the robot as the hero card and the **Get started** list for what is left (Wi-Fi, brain, personalize). Pairing means the robot and this computer hold the same six-digit key. The tick appears only when the robot says so.

## Gaps

- **GAP: no QR code for the hotspot** (not built). The person types the Wi-Fi name by hand.
- **GAP: no discovery on the robot yet.** The host advertises `_maipai-stackchan._tcp.local.` (`[discovery] advertise`, on by default), and the robot does not query it. Record shape: `docs/design/host-discovery.md`.
- **GAP: the host address is typed by hand** on the robot's phone page. A typo is the most likely first-run failure.
- **GAP: the robot does not check the address when you press Save.** It says "Saved" whether or not a host answers there.
- **GAP: no "host not found at <address>" message.** The robot says "Can't reach Home" for 3 seconds and does not name the address.
- **GAP: the wizard cannot tell a wrong Wi-Fi password from a wrong host address.** Both look like "nothing yet". The 60 second checks name both and have a button for each.
- **GAP: the host binds to the loopback address unless `MAIPAI_XIAOZHI_HOST` is set** (the hub image sets it to 0.0.0.0). A robot cannot reach a loopback-only host, and the host does not advertise.

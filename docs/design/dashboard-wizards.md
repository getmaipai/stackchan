# Dashboard wizards, sheets, confirm dialogs and locked rows

Status: written 2026-11-19 (lane wizard) with the Away wizard built. Owner feedback: the Away from home tab told him to get a key with no clear place to paste it, "Save address" meant nothing to him, and the page was overwhelming. The fix is one calm summary plus a wizard, and one set of shared parts every other flow uses. Code: `host/maipai_body/settings_ui_wizard.py` (components and CSS), `settings_ui_p_network.py` (the Away wizard). Tests: `host/tests/test_wizard_component.py`, `host/tests/test_away_wizard.py`.

## Rules

- A row opens a **sheet** when it is one decision, and a **wizard** when it has an order.
- Never a page of more than one screen of fields.
- Every wizard has a visible **Cancel** and says what was saved when it closes (Cancel, Esc and Done all say it).
- A wizard screen is short: one idea, one or two controls, at most two sentences.
- A dangerous action asks first, in a **confirm** dialog with Cancel as the default.
- A row, button or screen that needs something else shows **locked** (gray, a lock) with one plain line that says what it needs and a button that goes to the place that fixes it. Never a silent hidden field and never a blank.
- An error says what went wrong and what to do. It never shows a raw status, a code or a tool name.
- The key a person pastes (Tailscale, brain) is never echoed, never kept in the page, never stored in the browser.

## Audit: what is a wizard, a sheet or a confirm dialog

### Wizards (an order of steps)

1. **First run / Get started.** Pair, pick robot, Wi-Fi, brain, personalize. Ends in Home. Resumable, each step skippable.
2. **Add a robot.** Since USB first: plug it in, then the install wizard (name, character, Wi-Fi, brain, away, privacy, review, install; no six digits). The six digits and Keep stay in the hotspot way behind `#recovery`.
3. **Pairing alone.** The digits, Keep, the countdown. Reused by 1 and 2 (the Away wizard now says "adopt first" instead): one `pairStep`, drawn by `pairNowBox`, and `pairWizard` around it for Home.
4. **AI brain.** Three equal routes as big choices. Hosted: vendor sign-in code and the leave-hosted warning. Own: URL, model, Test connection. Home: address and pair.
5. **Firmware update.** Check, what changes, download, flash with progress, verify, the rollback line.
6. **Backup and restore.**
7. **Remote control setup.** What it allows, the token, which networks.
8. **Away from home.** Adopt first (plug it in with the USB cable; the lock points to Home) if needed, get a key, paste it, this computer's address, done. **Built.**

### Sheets (one decision, one field, or a choice with a preview)

- Wi-Fi add or edit a network (name, password, priority) and remove.
- Time source.
- Quiet hours schedule.
- Start from: the character picker with a live preview, and the copy-then-edit editor.
- Install a pack, style or game, with a preview and progress.
- Lock code set or change.
- Interpreter and language coach: the language pair.
- The language dropdown stays inline.

### Confirm dialogs (erase, forget, leave)

Reset robot. Forget pairing. Forget key (built, Away). Delete scores. Uninstall pack. Leave the hosted brain.

## Component spec

All of it is one definition each in `maipai_bot_host/settings_ui/wizard.py` (the framework; the pairing step and this bot's own needs stay in `host/maipai_body/settings_ui_unit.py`), loaded after the shell and before the pages (`settings_ui_table.js()`). No framework. They draw a native `<dialog>` opened with `showModal()`, so the page behind is inert.

### `wizard({title, steps, state, start, onDone, onCancel})`

- `steps[i]`: `{id, title, body(ctx) -> Node, valid(ctx) -> true | message, next(ctx) async -> undefined | message, needs(ctx) -> null | lock, hidden(ctx), primary(ctx)}`.
- `state` belongs to the caller (the Away wizard keeps it in `AWAYST[robot]`), so a closed wizard resumes. `start` is the step id to open on. The key a person pastes is never part of `state`.
- `ctx`: `state`, `saved` (what the wizard saved), `current`, `go(id)`, `refresh()`, `err(message)`, `save(text)`, `close()`.
- Back and Next move between the steps that are not `hidden`. Back keeps what the caller holds. Next runs `valid`, then `next`; a message from either stays on the screen in the error line. The last step's button says Done and calls `onDone`.
- Cancel (a visible button) and Esc both end with `onCancel`. A click on the dimmed page does nothing, so a stray click never loses a screen. The toast after closing says "Canceled. Saved so far: ..." or "Canceled. Nothing was saved."; Done says "Saved: ...". The last screen lists what was saved.
- A step with `needs` that returns a lock shows the locked panel instead of its body and disables Next. A step with `hidden` true is skipped until something sends the person to it (`go(id)`).

### `sheet({title, body | text, ok, cancel, danger, onOk, value})`

One decision, one field or a choice with a preview. Resolves `value()` (or `true`) on OK and `false` on Cancel or Esc. `onOk` may return a message, which stays in the sheet. `sheet.field({title, label, value, ok, validate})` is the one-field form.

### `confirmBox({text, okLabel})` and `ask(text, okLabel)`

A danger sheet: one sentence of what is erased and whether it can be undone, a solid red button with its own name ("Forget key", never "OK"), and **Cancel has the focus**. The base page's `ask()` is now this dialog, so there is one dialog in the page.

### `lockedRow({label, needs, message, fix:{label, go}})`, `lockFor(name, go)`, `gate(lock, live)`

A gray row with a lock icon, `data-needs`, one sentence and a fix button. `go` is a function, or a route string such as `system/updates`, or (inside a wizard) a step id. `lockFor` builds the lock from the one table `DEPS` in the component file, the same table as the dependency table below. `gate(lock, live)` returns the locked row when `lock` is set and the live row otherwise.

### Keyboard

- Opening moves focus into the dialog: a wizard focuses the step title on every screen, a sheet focuses its first field, a confirm focuses Cancel.
- Tab and Shift+Tab cycle inside the dialog and never leave it.
- Esc cancels. Enter in a field presses the primary button (or the field's own `onEnter`, as in the key field, which sends). Enter on a focused button is that button.
- Closing returns focus to the button that opened the dialog.

### ARIA

- `role="dialog"` (a confirm is `alertdialog`), `aria-modal="true"`, `aria-labeledby` the title.
- The error line is `role="alert"` with `aria-live="assertive"`, always in the page so the change is announced.
- The step dots are an ordered list of buttons. The current one has `aria-current="step"` and each has a label "Step 2/4: Paste the key here". A step not reached has a disabled dot. A reached one goes back.
- A locked row has `aria-disabled="true"`.

### Phone

Under 760 px wide a wizard, sheet or confirm is a full-width **bottom sheet** (left and right edges at the screen edges, bottom at the screen bottom, rounded top corners, slides up unless the person asks for reduced motion). On a wide screen it is a centered card of 560 px.

## Dependency table

Each item that needs something else shows the lock and its fix button, never a hidden field. "Done" rows are in the code with a test; the two "todo" rows sit in files another lane owns (the Wake word row of the Personalize page is in `settings_ui_table.py`, the games content is in the game files), so they still hide or just disable.

| Item | Needs | Message | Fix button | State | Test |
| --- | --- | --- | --- | --- | --- |
| Left menu: Personalize, AI, Network, Control, System (all but Home); search hits for them | at least one robot added | Plug in your first robot first. | Plug in a robot (goes to Home, which waits for the USB cable) | done | `test_nav_locks.py::test_webkit_proves_the_lock` |
| Away tab | the robot online | Needs the robot online. | Try again (reads again) | done | `test_away_wizard.py::test_an_offline_robot_shows_the_online_lock_and_try_again` |
| Away tab | firmware with Tailscale built in | Needs a firmware update with Tailscale built in. | Update firmware (System, Updates) | done | `test_network_tabs.py::test_chrome_a_robot_without_tailscale_gets_its_own_locked_line` |
| Away: Turn on, Forget key, Use it away | a key saved on the robot | Needs a key on the robot first. | Set up (opens the wizard) | done | `test_away_wizard.py::test_each_row_that_needs_a_key_is_locked_with_set_up_and_the_fix_opens_the_wizard` |
| Away wizard, step 0 and key screen | the robot adopted (set up over the USB cable) | Needs the robot adopted. Plug it in with the USB cable. | Show me how (closes the wizard and goes to Home) | done | `test_away_wizard.py::test_an_unadopted_robot_starts_at_adopt_first_with_the_reason_and_a_show_me_how_button`, `test_the_key_screen_is_locked_when_the_robot_lost_its_pairing_and_the_fix_goes_to_home` |
| Away wizard, key screen | a firmware that takes a sealed key | Needs a firmware update that takes a sealed key. | Update firmware | done | `test_away_wizard.py::test_a_unit_that_cannot_take_a_sealed_key_says_so_and_shows_the_robot_side_route` |
| Away wizard, address screen | this computer on Tailscale | Needs this computer on Tailscale to fill this in. | Get Tailscale (opens the download page) | done | `test_away_wizard.py::test_a_computer_without_a_tailscale_address_shows_the_lock_and_lets_the_person_type_one` |
| Away wizard, Test button | a key saved on the robot | Needs a key on the robot first. | Paste the key here (goes to the key screen) | done | `test_away_wizard.py::test_done_without_a_key_locks_the_test_button_and_points_back_to_the_key` |
| Stock brain route (Add a robot wizard and the Brain row) | the hosted route proven by a test build (`brain_route.HOSTED_PROVEN`) | The hosted route is not ready yet. It sends your voice outside your home, so it stays off until it works. Choose MaiPai Home or Your own model. | Choose another route (goes to the first screen) | done | `test_brainwiz.py::test_chrome_stock_is_locked_until_the_route_is_proven_and_then_saves` |
| Wake word row | the wake word package switched on | Needs the wake word package switched on. | How to turn it on | todo | none yet (row hides in `settings_ui_table.py`) |
| Make your own wake word | the wake word package switched on | Needs the wake word package switched on. | How to turn it on (opens a short how-to: the `robot.toml` line and a host restart; there is no packages page) | done | `test_dependency_locks.py::test_make_your_own_wake_word_is_locked_until_the_package_is_on_and_the_fix_says_how` |
| Wake phrase field | a trained wake model (the maker's installed model) | Needs a trained wake model. | Make a wake word (goes to the maker) | done | `test_dependency_locks.py::test_the_wake_phrase_field_is_locked_without_a_trained_model_and_the_fix_goes_to_the_maker` |
| Interpreter row and page | the interpreter package switched on | Needs the interpreter package switched on. | How to turn it on | done | `test_dependency_locks.py::test_the_interpreter_row_and_page_lock_until_the_package_is_on` |
| Language coach row and pages | the coach package switched on | Needs the language coach package switched on. | How to turn it on | done | `test_dependency_locks.py::test_the_language_coach_row_and_page_lock_until_the_package_is_on` |
| Jokes and games content | the content package switched on | Needs the content package switched on. | How to turn it on | todo | none yet (game files, not this lane) |
| Remote control, Head position, Overlays | the robot online (the cue-path banner stays) | Needs the robot online. | Try again (reads the robot again) | done | `test_dependency_locks.py::test_an_offline_robot_shows_the_online_lock_and_no_live_control_and_an_online_one_does_not` (three pages) |
| Install a pack, style or game (the six Packs views) | the robot online, and Wi-Fi joined | Needs the robot online. Or: Needs Wi-Fi joined on the robot. | Try again (reads the robot again) | done | `test_dependency_locks.py::test_a_robot_with_no_wifi_joined_shows_the_wifi_lock_with_try_again` |
| Updates | the robot online, and Wi-Fi joined | Needs the robot online. Or: Needs Wi-Fi joined on the robot. | Try again | done | `test_dependency_locks.py::test_an_offline_robot_shows_the_online_lock_and_no_live_control_and_an_online_one_does_not` |
| Lock and Change code | the robot online | Needs the robot online. | Try again | done | `test_dependency_locks.py::test_an_offline_robot_shows_the_online_lock_and_no_live_control_and_an_online_one_does_not` |
| Time source (System, Advanced) | a firmware with a time source | Needs a firmware update with a time source. | Update firmware | done | `test_dependency_locks.py::test_the_time_source_row_is_locked_on_old_firmware_and_live_on_new` (the Time page `settings_ui_p_time.py` still dims its own choices; another lane owns it) |
| Persona and voice name | a brain chosen (`GET /api/stackchan/brain` mode not none), and Home not owning them (Home keeps its plain note) | Needs a brain chosen. | Choose a brain (opens the brain wizard) | done | `test_dependency_locks.py::test_the_persona_box_is_locked_without_a_brain_and_the_fix_opens_the_brain_wizard` |
| Encrypted link | the robot adopted (the host holds its pairing key; the pairing state is not host_unpaired or unit_unpaired) | Needs the robot adopted. Plug it in with the USB cable. | Show me how (goes to Home) | done | `test_dependency_locks.py::test_the_encrypted_link_is_locked_on_an_unpaired_robot_and_not_on_a_paired_one` |

The one table in code is `DEPS` in `maipai_bot_host/settings_ui/wizard.py` (the framework; the pairing step and this bot's own needs stay in `host/maipai_body/settings_ui_unit.py`): `paired`, `online`, `key`, `sealed`, `tailscale`, `hostaddr`, `robot`, `wakepkg`, `wakemodel`, `interppkg`, `coachpkg`, `wifi`, `fwstyle`, `timesrc`, `brain`, `adopted`. A row adds its name there and calls `lockFor`, so the sentence and the button are written once; the words in the six languages are in `i18n_locks.py` and the tier 1 drafts in `i18n_tier1/<code>_locks.json`. The pages share four helpers (`settings_ui_p_system.py`): `robotLock(label, {wifi, down})` (the robot offline, and no Wi-Fi joined), `rereadUnits()` (what Try again does: reads the robot list again and draws the page), `pkgLock(name, package, label)` and `brainGo()`. A package that is off has no page to switch it on, so its fix button opens a short how-to sheet with the `robot.toml` line.

## Tracker

| Flow | State | Test file |
| --- | --- | --- |
| Shared wizard component | done | `host/tests/test_wizard_component.py` |
| Shared sheet and confirm component | done | `host/tests/test_wizard_component.py` |
| Locked row and `gate` | done | `host/tests/test_wizard_component.py`, `host/tests/test_away_wizard.py` |
| 8. Away from home (wizard, card, Details) | done | `host/tests/test_away_wizard.py`, `host/tests/test_away_page.py` |
| Confirm: forget key | done | `host/tests/test_away_wizard.py` |
| 1. First run / Get started | done: the install wizard (`installWizard` in `settings_ui_p_installwiz.py`) asks everything first and writes a robot that boots set up; Get started on Home lists what is left | `host/tests/test_install_wizard_ui.py` |
| 2. Add a robot | done: Adopt, Rebuild and Set up again from scratch open the same steps (USB first; character, color and name are one step); the hotspot wizard stays behind `#recovery` | `host/tests/test_install_wizard_ui.py`, `host/tests/test_usb_home.py` |
| 3. Pairing alone (as a wizard screen) | done: `pairStep` and `pairWizard` in `maipai_bot_host/settings_ui/wizard.py` (the framework; the pairing step and this bot's own needs stay in `host/maipai_body/settings_ui_unit.py`); Home's one blue Pair now opens it, the Network pair page button uses the same step; the Away wizard's step 0 no longer does (it says "adopt first", see the dependency table) | `host/tests/test_pair_wizard.py`, `host/tests/test_away_wizard.py` |
| 4. AI brain (shared steps: Add a robot wizard after pairing, and the Brain row of AI) | done: `brainSteps` and `brainWizard` in `settings_ui_p_brainwiz.py`; the small-stack install stays on the old `/brain` page behind one row | `host/tests/test_brainwiz.py` |
| 5. Firmware update | todo | |
| 6. Backup and restore | todo | |
| 7. Remote control setup | todo | |
| Sheet: Wi-Fi network | todo | |
| Sheet: Time source | todo | |
| Sheet: Quiet hours | todo | |
| Sheet: Start from character | todo | |
| Sheet: install pack, style or game | todo | |
| Sheet: lock code | todo | |
| Sheet: interpreter and coach language | todo | |
| Confirm: reset robot | todo | |
| Confirm: forget pairing | todo (the Pair now box asks today through `ask()`, which already draws as a confirm) | |
| Confirm: delete scores | todo | |
| Confirm: uninstall pack | todo | |
| Confirm: leave hosted brain | done: asked inside the brain steps before the new route is saved, Cancel has the focus | `host/tests/test_brainwiz.py` | |
| Dependency locks outside Away | done, except the two rows other lanes own (see the table) | `host/tests/test_dependency_locks.py` |

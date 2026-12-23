# Dashboard unification inventory (2026-12-15)

Goal: StackChan and Reachy Mini run the same dashboard and settings code from commons `bot-host`. Both repos pin `bot-host-v0.32.2` (commit 556ddfb885f3015feb8563dbfcc06d0ef34c2d3e).

## Done

- Shared left-top slot `seams.set_left_top` (0.30.0), the robot picker `shell_style.unit_picker_html` (0.32.0, one robot draws nothing), the drift guard `python -m maipai_bot_host.drift_guard` with a parity test (0.31.0), no double left column in other languages (0.32.2).
- StackChan draws its picker on every shared page (`stackchan_dashboard.left_top_html`); the settings page keeps its richer selector (`settings_ui_p_leftcol.py`). The pairing page uses the shared shell.
- Both repos run the guard in `check.sh`; allow lists: `docs/design/shared-code-allow.txt` (each line has a reason).
- Dead copies deleted in both: `i18n_tier1.py`. Reachy `seams.py` renamed `host_seams.py`; StackChan `dashboard_hooks.py` renamed `stackchan_dashboard.py`. Stale boundary-debt lines dropped (Reachy 66 to 5, StackChan 115 to 43).

## What stays, with the reason (StackChan allow list)

| Module | Verdict | Reason |
|---|---|---|
| `config.py`, `dashboard/server.py`, `spec_pin.py` | stay | Subclass or pin of the shared module with StackChan's own keys and layout. |
| `settings_ui_p_*.py` (addrobot, ai, behavior, characters, games, home, installwiz, leftcol, lock, network, packs, personalize, remote, system, time, usb, voice, wifi) | stay | StackChan pages of the shared engine: rows and wording only this robot has. |
| `settings_ui_table.py`, `settings_ui_unit.py` | stay | StackChan's `SettingsTable` and per-robot layer (HOOKS boot, gate, context). |
| `settings_ui.py`, `settings_ui_nav.py`, `settings_ui_character.py`, `settings_ui_facewait.py`, `settings_ui_family.py`, `settings_ui_link.py`, `settings_ui_lock.py`, `settings_ui_pages.py`, `settings_ui_polish.py`, `settings_ui_wakemaker.py` | move, then delete | Old-look panel scripts still wired in. Each moves into a `settings_ui_p_*` page as it is rebuilt. |

## Boundary debt: verdict and reason per group

StackChan `docs/design/boundary-debt.txt`:
- 8 firmware patches and 3 body patches: stay, StackChan firmware and its flash layout.
- `dashboard/*` (3 files): stay, a 37-line subclass that keeps the pairing store; no copied code.
- 12 modules under `bodies/stackchan/` and `vision/` (ambient_vision, announce, companion, meeting_faces, music_identify, owner_levels, person_tracker, presence_watch, routines, jpeg, look_fast, detect): move to Home or commons in their own slices. They are Home-grade features or SDK-dependent code; each move changes recognition or presence behavior and needs a robot to verify, so none is done blind here.
- 16 `docs/user/*.md` pages: stay. They differ from the shared page of the same name by 80 to 100 percent of their lines (StackChan setup text, written for this robot), so they are not token copies. The shared pages generate into `docs/user/shared` as in Reachy once the names no longer collide; that rename changes published addresses and is the owner's call.

Reachy `docs/design/boundary-debt.txt`: `vision/detect.py` stays (same file as StackChan's; subclasses the robot SDK's face detector, which commons must not import), 3 docs pages stay (Reachy-specific text). `link/discovery.py` was dead (nothing imported it but its own test) and is deleted with that test.

## Open

1. Move the 12 modules above, then the docs rename, then rebuild the old-look StackChan cards as new-look pages (needs a robot).
2. Neither bot is deployed to the Studio or a robot; a deploy needs the owner's word.

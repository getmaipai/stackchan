# Adoption screens on the robot (design note, 2026-11-21)

Owner feedback from the install wizard: the robot's screen stayed on "Waiting for adoption" after Start was clicked, and on the restart a different message flashed past too fast to read. This page says what the firmware does today and what it should do. Nothing here is built.

## What the robot does today

The screens live in `maipai_setupqr.cc` (the flow) and `maipai_boot_ui_core.h` (the screens). The flow reads one setup state (`maipai_setup_state_get`) every 66 ms while a screen is up:

| State | Meaning | Screen today |
|---|---|---|
| none, no computer on the USB port | robot not set up | "Plug me into your computer" |
| 1, computer on the USB port | the dashboard has not started the install | "Waiting for adoption: open the dashboard and press Adopt" |
| 2 or 3 | phone or computer joined, joining Wi-Fi | adopting step "joining" |
| 4 | Wi-Fi failed | join failed (lights show it) |
| 5 | looking for the host | adopting step 2 |
| 6 | host found | adopting step 3 |
| 12 | online | joined |
| 13 | the host closed before its hello | "approve me" steps (5, then 6 after 30 s) |

The robot learns that the install has started in two ways: a vendor request over the cable (the installer announces it before the flash starts), or the flash itself, which resets the robot into the new app, whose record carries the adopting mark. While the flash runs the robot is in the ROM downloader, so its screen shows nothing new: the last picture stays on the glass.

## Why the screen can stay on "Waiting"

1. The "Waiting" screen is shown for state 1 and is hidden only when the state changes. If the host never sends the announce (or the running image has no handler for it), nothing changes the state until the flash resets the chip, and during the flash the LCD keeps the old picture.
2. At the reset the new app starts, shows the boot screen chosen by `msq_boot_screen` (a different message for "finish setup", "adopting" and "start setup"), and replaces it within a second when the setup state arrives: that is the flash of a message too fast to read.

## What it should do

| Moment | Screen text (plain words) |
|---|---|
| The host starts the install | "Connecting to your Wi-Fi..." at once |
| Wi-Fi joined | "Joined. Finding your computer..." |
| Host found and approved | "Adopted" for two seconds, then the face |
| Wi-Fi failed | "The Wi-Fi did not accept the password. Check it on your computer and try again." |
| Host not found | "I joined the Wi-Fi but cannot see your computer. Check that the dashboard is open." |

Rules: each screen stays up at least 1.5 seconds (a minimum dwell in the flow, so a fast sequence reads as steps); the boot screen after the reset is the same screen the robot showed before it, not a new message; every failure says what to do.

## Questions for the host side (the wizard owner)

1. Which request does the wizard send to the robot when Start is clicked, and in what order relative to the flash (announce, then credentials, then flash)?
2. What was the robot's build when the owner saw the wait? The announce handler is in firmware patch SF164; an older image ignores it.

## Plan

One small patch (a dwell rule in `maipai_setupqr_core.h`, the text changes, the same screen kept across the reset) with a host test of the rule and the strings, held for a Codex lane. Goldens for the new screens come from the playground's renderer.

## The update cover look for adoption and first boot (owner request, 2026-11-21)

The owner likes the update cover (`StackChanAvatarDisplay::ShowUpdateCover`, `board/stackchan_display.cc`, called through `hal_bridge::update_cover(percent)`, used by `maipai_update.cc`). Adoption and the first boot after the flash use the same cover: same background, ring and type, with a title and one caption line instead of "Updating".

| Moment | Cover | Notes |
|---|---|---|
| The announce (vendor request 0xF2) arrives, before the flash | "Adopting" and "Installing. Keep the cable plugged in." | Shown at once. The chip then enters the ROM downloader, where the screen cannot change; this finished cover is what stays up during the flash. |
| First screen after the flash reset | The same cover, same text, same ring position | Not the plain boot message. The new app shows it from its first frame (`msq_boot_screen` picks it) so the flash reset is invisible to the eye. |
| State 2 or 3 (joining Wi-Fi) | "Connecting to your Wi-Fi..." | Ring at 33 percent. |
| State 12 (online), then 5 and 6 | "Joined. Finding your computer..." | Ring at 66 percent. |
| Host found and approved | "Adopted" for two seconds, then the face | Ring full. |

Rules: a cover stays up at least 1.5 seconds (the dwell rule above); a failure shows the existing failure text on the same cover with no ring; the cover costs no memory while off (it is the one the update path already builds).

Build as one small patch after SF228: a `show_cover(state)` core (state to title, caption, ring percent; pure, host-tested with the strings and the dwell), the flow calling it from `maipai_setupqr.cc`, the boot choice in `maipai_boot_ui_core.h`, and a dev tool `self.system.show_cover` (dev builds only, remote gate like capture, states `adopting`, `wifi`, `finding`, `adopted`, `fail`, `off`) so every state can be opened on the robot and captured. Goldens come from the renderer for each state.

# Hotspot setup: captive portal, QR cover, Improv over USB

**Current rule (patches SF144 to SF147): exactly three setup screens; everything else is the regular screen.**
1. **Connect to Wi-Fi.** An adopted robot (pairing key or applied record) with no working Wi-Fi, or the Wi-Fi page > Change Wi-Fi (the Wi-Fi tile of the tile page) (a Cancel button, ends after a join, Cancel or 5 minutes, and Cancel and the timeout keep the old Wi-Fi). It shows a QR, "Scan to join" and the network name. Nothing else: no code, no address. The hotspot is WPA2 with a random 12-character password made fresh for each session; the password exists only inside the QR (`WIFI:T:WPA;S:<name>;P:<password>;;`), so a phone joins in one scan and a passer-by cannot join. The setup page therefore needs no code: it is reachable only by a device that joined with that password. The page is Wi-Fi only (networks, Other network, password with Show, Connect, plain result) in six languages (en, es, fr, de, pt, it).
2. **Adopting.** While an adoption is in progress (the record was applied, `mp_prov/adopting` = 1, and the host has not yet called `self.adoption.finish` after the first paired connection) the robot shows a calm progress ring and "Setting me up..." and then the regular screen. It gives way after 10 minutes so a lost host never traps the screen, and a failed Wi-Fi join goes to screen 1.
3. **Connect to computer.** A robot that is not adopted: a big USB graphic and one line, "Start setup: plug me into your computer", or "Finish setup: plug me back in" when the adoption was interrupted (a record sits on the robot that was never applied, or the app is missing). No hotspot.
Reset clears the key, the record and the adoption mark, which returns the robot to screen 3. Improv and the provisioning record are the cable route and keep their own host and key fields. There is no hidden gesture and no pairing-digit setup screen.

**Risk of the WPA2-in-QR design (two lines).** Anyone who can see the robot's screen can scan the QR and join for the length of the session (5 to 8 minutes), which is the same trust as reading a code off the screen; a remote attacker would need to crack a WPA2 handshake of a random 12-character password (about 69 bits) within that window, which is not practical. The page now has no second factor, so a device that joined can set the home Wi-Fi only: it cannot read or change the host, keys or pairing (those fields no longer exist on the page).

A robot with no Wi-Fi opens an open hotspot named `stackchan-XXXX`. Patches SF137, SF138 and SF140 make joining it
a one-scan, no-typing step. Patch SF139 (docs/design/provisioning.md) skips the hotspot for an installer that
writes the setup record.

## SF137 captive portal

Why "nothing opened": the hotspot's DHCP offered no name server (the ESP-IDF default, `dhcpserver.c` sets the DNS
offer off), so a phone never asked the robot's catch-all DNS, never saw the probe redirect, and showed no page. Now:

- DHCP offers 192.168.4.1 as the name server and the setup page as the captive-portal address (RFC 8910, option 114).
- The name server (`portal/maipai_captive_core.h`) answers every name with 192.168.4.1 (A), and answers AAAA, HTTPS and
  every other type with an empty NOERROR so a phone falls back to IPv4 at once. The stock responder put its answer
  after the query's EDNS record and answered AAAA with an A record; strict resolvers drop that.
- The probes (Apple `hotspot-detect.html` and `library/test/success.html`, Android `generate_204` and `gen_204`,
  Windows `connecttest.txt` and `ncsi.txt`, Firefox `success.txt`) and every other path redirect to the page.
- The setup code still guards the form. The responder and its task exist only while the hotspot is open.

Cost: +1,280 bytes of app, 3 KB task stack and 512 B buffers only while the hotspot is open.

## SF138 QR cover

The hotspot screen shows a Wi-Fi join QR (`WIFI:T:nopass;S:stackchan-XXXX;;`), the name and the six-digit code beside
it. A touch swaps to a QR for `http://192.168.4.1/` and back. The cover is built when the hotspot opens and deleted
when it closes. The encoder is LVGL's `lv_qrcode` (already in the tree, previously not linked): no new code to maintain.
Measured: +8,336 bytes of app (the encoder gets linked). Draw time and heap while the cover is up are for the bench to
measure; the widget holds two 1-bit canvases of 150 by 150 pixels (about 2.8 KB each).

## SF140 Improv over USB serial

The open Improv Wi-Fi serial standard, so a browser installer can configure the robot right after flashing: scan,
send Wi-Fi settings, device info, and the vendor command 0xF0 that sets the host address, the name index and the
language. It runs only while the hotspot is open, never on a robot with Wi-Fi. The packet code is
`portal/maipai_improv_core.h`. A bench build (serial tools on) does not start it, because the cable belongs to the tool
reader; use a shipped-kind build to test it.

## Reading a QR with the robot's own camera (feasibility only, nothing built)

An installer or dashboard could show a QR holding the Wi-Fi name, password and host address, and the robot could scan it
with its camera. Needs: the camera cue open (its indicator stays on, as for any camera use), a decoder such as quirc
(ISC license, C, no dependencies), and PSRAM for a grayscale frame and the decoder's working memory. Estimated at 150
to 250 KB of PSRAM for a 320 by 240 frame while scanning, none when idle; this is an estimate from the decoder's
structure, not a measurement. The hotspot screen would show the camera view with a frame guide for at most 60 seconds.
Wi-Fi passwords in a QR are read by anyone who sees the screen, so the dashboard page that shows it must be local and
short-lived. Size: M to L. Build it only if the QR-on-robot join and Improv do not cover the installs.

## Unplug cases and the adoption marker (patch SF150)

The marker is the record itself: the installer writes the NVS record (`mp_prov`, `ver` 1, no `done`) BEFORE it writes the app image, and writes the app image LAST, so an interrupted flash leaves a record with no applied mark. The app, once it boots and applies the record, sets `adopting`; the host clears it with `self.adoption.finish`.
| What was unplugged | What the robot shows |
|---|---|
| after the record, before a valid app (no valid app) | Finish setup: plug me back in. Only a fallback app can draw this; with today's single app the screen stays black (plan in firmware-state.md). |
| app running, record applied, host never finished | Adopting (ring and "Setting me up...") until finish, or 10 minutes |
| finished (`self.adoption.finish` called) | the regular screen |
| no record and no key | Start setup: plug me into your computer, drawn about 1.1 s after reset (SF150), not at 5.8 s |
The choice is `msq_boot_screen` in the tested core (setupqr_core_test.c: marker and no app; marker, app, no host; finished).

## Risk note: the serial reader on an unadopted robot (patches SF158, SF161 to SF163)

A robot that is not adopted now runs a small serial reader on the USB cable (the Improv reader of SF140 in scan-only mode). What it answers: current state, device information, the Wi-Fi scan (standard command 4 and the vendor command 0xF1 with channel and auth word). What it refuses: send Wi-Fi settings and set host (Improv error 2 and a plain log line), so no credential or address can be written through it. The scan starts the Wi-Fi station only for about 3 seconds, lists up to 20 networks on 2.4 GHz, strongest first, and puts the radio back; no access point, no page, nothing is sent on the network, so a person must hold the cable to use it (the cable is the proof of possession). Reading networks is information only, the same list any phone shows.
Risks and how they are held: (1) a second task and the USB driver buffers on an unadopted robot (4 KB task stack and about 1.5 KB of buffers; the bench measured the stack margin at 3,068 to 3,244 bytes and no overflow); (2) the reader reads every byte on the cable, so a tool that writes other data there is ignored until it sends the Improv header; (3) a scan while the setup hotspot is open is refused with a plain sentence. The reader ends when the robot is adopted (the flash resets it into the new app). Bench evidence: b155 scantest, three runs, raw logs; six to eight networks per scan, none on another band, no duplicate names, each scan 2.7 to 3.1 s, a repeat scan works at once, no resets other than the bench's own port open. Not yet measured: heap before, during and after a scan (the next build logs it) and the radio state afterwards. Fallback: the b151 image (scan off) is the documented fallback; the switch is CONFIG_MAIPAI_UNADOPTED_SCAN.

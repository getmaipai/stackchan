# 50 Adoption and pairing

Placement: unit firmware layer 1 (foundation), plus the host's installer and pairing store. Verdict: PORT. Covers and the still face are drawn by the layer 1 screen owner, so setup shows with layer 4 off. The flow below is built (SF136 to SF165, SF235, UX36, UX38); this design fixes its order, its screens and the gaps between them.

Ported patches: SF139 to SF143 (provisioning record, install = setup), SF141 (setup state machine), SF136 (host found by mDNS), SF137 (captive portal), SF140 (setup over the cable), SF148 (no digit pairing), SF149 (no hotspot unless adopted), SF155 (computer on the port), SF157, SF164, SF235 (adoption cover), SF130 to SF133 (link proof), SF128 and SF33 (encrypted link switch), R01 (reset), P01 to P05 (setup page), SF36 (setup idle timeout), UX05a to UX12 (first run), SF106 (locked unit keeps network setup).
Seams: the stock board's network start calls `mp_setup_start()`; the stock Wi-Fi component's access point file is swapped by `firmware/portal/portal.cmake` (no patch); the stock protocol hello calls `mp_link_hello_features()` and `mp_link_after_hello()`.

## One rule

A robot is adopted by one host at a time, and the USB cable proves the person holds the robot. There is no code typed on a screen. Being adopted means: the link key K (32 bytes) is in `mp_link/k` and a host address is saved.

## What is stored, and where

| Secret or id | Where on the unit | Where on the host | Made by |
|---|---|---|---|
| Link key K | `mp_link/k` | pairing store, under the Device-Id | host random generator at install |
| Device token | `websocket/token` | SHA-256 of it only | host at install |
| Device-Id | the Wi-Fi MAC, never changes | approved list | hardware |
| Client-Id | `board/uuid`, new after every reset | logged only | unit at first boot |
| Wi-Fi networks (up to 3) | saved network list | not kept | person, at install |
| Host address | `websocket/url` (typed wins over found) | | installer or mDNS |
| Update public key | compiled into the image | release folder | release build |

Nothing reads `mp_prov` over the network. The record's secrets are erased from `mp_prov` after they are applied. The `nvs` partition is not encrypted: the install image is as secret as the Wi-Fi password in it.

## First boot and adoption (the person's view)

Each screen stays up at least 1.5 s (dwell rule in `maipai_setupqr_core.h`), and the screen after the install reset is the same cover the robot showed before it, so the reset is not seen.

| Step | Robot state (SF141) | Screen | Lights |
|---|---|---|---|
| 1 Power on, never adopted | not adopted, no computer | "Plug me into your computer" | setup color, slow |
| 2 Cable in | computer on the port (SF155: 1,000 ms of host signal, off after 500 ms) | "Waiting for adoption. Open the dashboard and press Adopt." | |
| 3 Person presses Adopt | announce request arrives over the cable | cover "Adopting", caption "Installing. Keep the cable plugged in." | ring 0 percent |
| 4 Installer writes the signed release and the record | ROM downloader, screen frozen on the cover | (same cover) | |
| 5 Reset into the new app | record applied, `adopting` = 1 | same cover from the first frame | |
| 6 Wi-Fi join | `joining_wifi` | "Connecting to your Wi-Fi..." | ring 33 percent |
| 7 Joined, host search | `looking_for_host` | "Joined. Finding your computer..." | ring 66 percent |
| 8 Host hello, link proof accepted, host calls `self.adoption.finish` | `paired` | "Adopted" for 2 s, then the face | ring full |
| 9 First run (skipped when the record has `finish` = 1) | | language, name, brain, privacy, done | |

The record (`mp_prov`, `docs/design/provisioning.md`) carries Wi-Fi, host, K, token, name, language, brain route and the kit. Applying it is repeatable: `done` = 1 is written last, so a power cut during the apply applies it again at the next boot.

## Own-LLM host or MaiPai Home: the same robot

The robot knows one host address, one K and one token. It speaks the same unit protocol to both. What differs lives on the host side:

- **Own-LLM host** (this repo's host program): it installs the robot itself (step 3 to 8) and holds K and the token digest.
- **MaiPai Home**: Home runs the same listener spec (plain port with the link proof, TLS-PSK port with the same key derivation, `docs/design/encrypted-link.md`). When Home pairs a robot that a host program then serves, Home hands that host `(Device-Id, Client-Id, token SHA-256)` and the host adopts it with `PairingStore.adopt_device`. Nothing else is exchanged.
- The brain route (`mode`: 0 Home, 1 own servers, 2 set one up) is saved on the robot and sent in `first_run_done`; it changes nothing on the robot.

## Every connection after adoption

1. WebSocket upgrade with `Authorization: Bearer <token>`, `Protocol-Version`, `Device-Id`, `Client-Id`.
2. The robot sends its hello (`features.link_proof: true` when it holds K; `tls_psk: true` when built with the encrypted link).
3. The host answers with a fresh `session_id` (16 to 64 safe characters), or closes before its hello (code 1008) when it has not approved this Device-Id.
4. Within 100 ms the robot sends `{"type":"proof","session_id","device_id","mac"}`: HMAC-SHA256 under a key derived from K, first 16 bytes, base64. Reference: `scripts/link-proof-vector.py`; C test `link_proof_core_test.c`.
5. The encrypted link is a separate switch (default off). On: the host asks `self.link.set_encrypted {"enabled": true}`, waits for `ok`, then sets its policy to `required`; the robot then uses TLS 1.2 with a pre-shared key on port 18775. Off: host policy first, then the robot.

## Changing Wi-Fi on an adopted robot

Settings, Wi-Fi, Change Wi-Fi opens the hotspot `MaiPai-StackChan-<last 4 hex of the MAC>` for 8 minutes with a six-digit setup code on the screen (5 wrong codes lock the window). Phones open the page by themselves (DHCP names the robot as the name server, SF137). The page sends network, password and an optional host address. The cable setup reader runs only while this hotspot is open. A robot that is not adopted opens no hotspot (SF149).

## Factory reset and adopting again

- **Reset** (R01): swipe up for Quick settings, Reset, hold 3 s on the confirm screen. A pending mark is written first, then every namespace except the head and radio calibrations is erased: Wi-Fi, K, token, first-run answers, face, route. The robot shows "Plug me into your computer".
- **New in this design**: before erasing, the robot sends `factory_reset` (Device-Id, uptime) and waits at most 2 s for the host's acknowledgment, so the host marks the robot "reset by hand" instead of reporting a failed proof later. With no host, it erases anyway.
- **Forget from the host**: `self.link.forget` erases K; the robot returns to the Connect to computer screen after its next restart.
- **Adopting again** (same host or a new one): plug in and press Adopt. The new record overwrites K and the token; the host replaces its record for that Device-Id. The host approves by Device-Id, never by Client-Id (it changes after every reset).

## Failure modes

| What went wrong | How the robot knows | Screen text (plain words, says what to do) |
|---|---|---|
| Wrong Wi-Fi password | radio disconnect reason (SF141 `wifi_failed wrong_password`) | "The Wi-Fi did not accept the password. Check it on your computer and try again." |
| Network not found | disconnect reason `network_not_found` | "I cannot see the network <name>. Move me closer to the router or check the name." |
| No host found, or several | mDNS: none or more than one answer in 10 s | "I joined the Wi-Fi but cannot see your computer. Check that the dashboard is open." |
| Host not approved | host closes before its hello, twice in a row | "Approve this robot in the dashboard." |
| Proof rejected (host lost K) | `proof_rejected` frame before close (SF133) | "The host did not accept this robot's pairing. Pair it again from the web app." Next try after 5 min. |
| Bad install record | record check fails at boot (`maipai_prov_core.h`) | today: a plain serial line and the hotspot. Conflict with SF149 (no hotspot unless adopted). New rule: "Setup did not finish. Plug me into your computer and press Adopt again." No hotspot. |
| Adoption never finishes | `adopting` still 1 after 10 min | the cover gives way to the face with "Setup is not finished. Open the dashboard." |
| Screen dark after the install reset | stuck power on (see 40) | the dashboard says: "If the screen stays dark, unplug the cable, switch the battery off for 10 seconds, then plug it back in." |
| Cable is a charger only | no USB host signal (SF155) | stays on "Plug me into your computer"; the dashboard names a data cable |

## Layer switches

All of this is layer 1. The setup page, the name server and the cable reader cost nothing at run time on an adopted robot whose Wi-Fi works: they start only on Change Wi-Fi and are freed on stop (P02). The encrypted link is `CONFIG_MAIPAI_LINK_PSK` (off: no code).

## Lane units (each 1 to 6 files with a test that fails first)

| Unit | Files | Failing test first |
|---|---|---|
| U50-1 bad record waits for the cable | `maipai_prov_core.h`, `maipai_setupqr_core.h` | `prov_core_test.c` and `setupqr_core_test.c`: a bad record on an unadopted robot gives the "Setup did not finish" screen and starts no service |
| U50-2 `factory_reset` event | `maipai_reset_core.h`, reset screen file | `reset_core_test.c`: the event is pushed before the first erase; erase runs after 2 s with no answer |
| U50-3 host marks the reset | host pairing store | `host/tests/test_factory_reset_event.py`: the robot shows "reset by hand", no proof alarm |
| U50-4 dwell and same cover across the reset | `maipai_setupqr_core.h`, `maipai_boot_ui_core.h` | `boot_ui_core_test.c`: after an install reset the first screen equals the last one before it; each screen holds 1.5 s |
| U50-5 adoption timeout text | `maipai_setupstate_core.h` | `setupstate_core_test.c`: 10 min with `adopting` gives the "not finished" text |

On the robot (phase 2, once each, with the owner present for the USB part): full adoption from an erased robot; Change Wi-Fi to a second network and back; reset and adopt again; proof rejected after the host forgets K. Screens captured with the dev capture tool and judged.

# How it works: Networking and pairing

Made by `scripts/gen-how-it-works.py` from `docs/design/foundation/systems.json` and the code. Do not edit this page: change the area in the manifest, or the code, then run `bash scripts/repo-map.sh`.

Area: `network-and-pairing`. Systems: `net`, `link`, `ident`. Status: partial. Checked against the code of 2026-11-25.

The robot joins a saved Wi-Fi network. A person adds networks over the USB cable at install, or on the setup page that Change Wi-Fi opens. Once Wi-Fi is up, the robot looks for its host (mDNS) unless a typed host address is saved. It then opens a WebSocket and sends its hello. The host closes the socket before its hello when it has not approved the robot's Device-Id. After the host's hello, the robot sends the first-frame proof, an HMAC under its pairing key. A task named `ws_reconnect` retries on a growing delay. A supervisor replaces that task when it stops beating. The net path check is only a self-check line: it names the network in use but does not control retries.

| Piece | Owner (component id) | Key files | Status | Proof on the unit (read-only) |
|---|---|---|---|---|
| Wi-Fi station and saved networks (up to 10) | `net.wifi`, `net.saved` | `fw:main/hal/hal_network.cpp`, `fw:main/hal/hal_mcp.cpp:573`, `fw:managed_components/78__esp-wifi-connect/ssid_manager.cc:9` | shipped | `self.logs.read`: line `unit wifi: {"state":"ws_up","wifi":1,"rssi":...}`. Also `self.network.test` and `self.wifi.list_saved` (read, not on the lab list). |
| Setup hotspot `stackchan-XXXX` (WPA2, random password carried only by the on-screen QR code, open 480 s) and its setup page | `net.portal` | `fw:portal/maipai_wifi_configuration_ap.cc:365`, `fw:portal/maipai_portal_core.h:17`, `fw:portal/maipai_portal_core.h:143`, `fw:main/hal/maipai_setupqr.cc:438` | shipped | `self.logs.read`: `Setup hotspot stackchan-XXXX is open for 480 seconds`. A robot that is not adopted refuses: `Change Wi-Fi refused: this robot is not adopted`. |
| Adoption screens and install record (record applied once, `done` written last) | `ident.install` | `fw:portal/maipai_provision.cc:186`, `fw:portal/maipai_setupstate_core.h`, `fw:main/hal/maipai_setupqr.cc:456`, `docs/design/provisioning.md` | shipped | `self.logs.read`: `early screen: saved networks N, adopted N, record V/D, adopting N -> screen N` and `Setup record applied: N network(s)`. |
| Network path check (NR01 core, NR02 check): ranks `home` 10 over `private` 5 and reports which is up | `net.reconnect` | `fw:main/hal/maipai_netpath_core.h`, `fw:main/hal/maipai_diag.cc:69`, `host/tests/firmware/netpath_core_test.c` | partial | `self.diag.run`: check line `net.path ok using the home network` (`warn` on the private network, `FAIL` with none). |
| Link session and reconnect: one socket, hello, delays 0.5 s doubling, wait capped at 5 s for 2 min away, 15 s to 5 min, 30 s to 10 min, 120 s after | `link.session` | `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:431`, `fw:main/hal/maipai_reconnect_core.h:25`, `host/tests/firmware/reconnect_core_test.c` | shipped | `self.logs.read`: `Hub connect failed (attempt N, N ms), retry in about N ms`; `unit wifi:` lines with state `ws_up`, `ws_retry`, `ws_down`. |
| `ws_reconnect` watchdog: no beat for 180 s closes the socket, the next 180 s replaces the task, the next 180 s restarts the unit (`watchdog:ws_reconnect`) | `link.session` | `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:80`, `fw:main/hal/maipai_super.cc`, `fw:main/hal/maipai_super_core.h`, `host/tests/firmware/super_core_test.c` | shipped | `self.version.get` field `watchdog`: entry `{"name":"ws_reconnect","armed":true,"kicks":N,"restarts":N,"reboots":N,"age_ms":N}`. A healthy task shows an `age_ms` of a few seconds. |
| Link proof, proof rejected wait, encrypted link (TLS-PSK, off until the host sets it) | `link.proof`, `link.psk` | `fw:main/hal/maipai_linkpsk.cc:119`, `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:318`, `host/maipai_body/bodies/stackchan/xiaozhi/link_security.py`, `host/maipai_body/bodies/stackchan/xiaozhi/server.py:690` | shipped | `self.version.get` field `features.link_proof` is `true` when a key is held. `self.logs.read`: `The host rejected the link proof: waiting 5 minutes before the next try`. |
| Pairing record owner (ID01): save, load, forget the 32-byte key in NVS `mp_link` keys `k` and `enc` | `ident.pairing` | `fw:main/hal/maipai_ident_pairing.cc`, `fw:main/hal/maipai_linkpsk.cc:75`, `fw:main/hal/maipai_linkpair.cc:54`, `host/tests/test_ident_pairing_owner.py` | shipped | `self.version.get` field `features.link_proof` (key held). `self.tailnet.status` fields `paired` and `link_encrypted` (read, not on the lab list). |
| Host address owner (ID02) and mDNS search: saved in NVS `websocket` keys `url` and `url_found`; a typed address always wins | `ident.pairing` | `fw:main/hal/maipai_ident_host.cc`, `fw:main/hal/maipai_hostfind.cc:36`, `fw:main/hal/maipai_hostfind.cc:61` | shipped | `self.logs.read`: `found one host and saved it`, `found N hosts, saved none` or `no host answered (or an address was typed)`. |

## Known gaps

- `net.path` is a check only. Nothing sends the `net_path` event named in `fw:main/hal/maipai_netpath_core.h:54`, and the Wi-Fi code does not call the policy (`fw:main/hal/maipai_diag.cc:69` is its only user).
- The doc `docs/design/foundation/50-adoption-and-pairing.md` still says the hotspot is `MaiPai-StackChan-<4 hex>`, has a six-digit setup code and keeps 3 networks. The code says `stackchan-XXXX` (`fw:portal/maipai_portal_core.h:143`), a QR-only WPA2 password (`fw:portal/maipai_wifi_configuration_ap.cc:420`) and 10 networks (`ssid_manager.cc:9`).
- The `factory_reset` event in doc 50 is not built. `fw:main/hal/maipai_reset.cc` erases without sending it.
- The wait between tries is capped at 5 s to 120 s by time away, but `kMaximumDelayMs = 30000` in `fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:434` only limits the number printed in the retry log line. That printed number can differ from the real wait.
- `docs/dev/systems/net.md` calls `net.reconnect` designed and lists no `net_path` sender; `docs/dev/systems/link.md` lists `link_up` and `link_down` events, but the code sends `ws_up` and `ws_down` inside the `wifi` event (`fw:xiaozhi-esp32/main/protocols/websocket_protocol.cc:474`).

## Unproven

- UNPROVEN: the setup page, the Wi-Fi join, adoption end to end and Change Wi-Fi work on the running robot. Deciding check: `self.logs.read` after a Change Wi-Fi on an adopted bench robot, line `Setup hotspot stackchan-XXXX is open for 480 seconds`, then `self.network.test` step `wifi` state `ok`.
- UNPROVEN: the host closes a socket for an unapproved Device-Id before its hello twice and the robot then shows "waiting for approval". Deciding check: `self.logs.read` line `Home closed the connection before its hello twice: this unit is waiting for approval`.
- UNPROVEN: the 180 s supervisor stages (close, replace, restart) fire on a real stall. Only the unit test `host/tests/firmware/super_core_test.c` proves the rule. Deciding check: `self.version.get` field `watchdog` after a long host outage, entry `ws_reconnect` with `kicks` above 0 (only seen if the task stalled, not on a normal outage).

## Read it live

`stackchan map` prints these from the robot in one call (read-only tools only).

- `self.version.get`: `watchdog`

## From the code

Everything below is read from the code on each run.

Unit tools (21): `self.adoption.finish`, `self.bench.link_selftest`, `self.bench.setup_state`, `self.brain.set_route`, `self.brain.status`, `self.link.forget`, `self.link.set_encrypted`, `self.network.prefer_tailnet`, `self.network.test`, `self.system.show_cover`, `self.tailnet.seal_challenge`, `self.tailnet.set`, `self.tailnet.set_sealed`, `self.tailnet.status`, `self.time.get_source`, `self.time.set_source`, `self.time.status`, `self.wifi.add`, `self.wifi.forget`, `self.wifi.list_saved`, `self.wifi.switch`.

Build switches its patches add (8): `CONFIG_MAIPAI_CLOUDTEST`, `CONFIG_MAIPAI_LINK_PSK`, `CONFIG_MAIPAI_NETTEST`, `CONFIG_MAIPAI_TAILNET`, `CONFIG_MAIPAI_TAILNET_HOSTNAME`, `CONFIG_MAIPAI_TAILNET_MAX_PEERS`, `CONFIG_MAIPAI_UNADOPTED_SCAN`, `CONFIG_MAIPAI_WIFI_PORTAL`.

Firmware files its patches touch (125; the number is how many patches): `firmware/xiaozhi-esp32/main/protocols/websocket_protocol.cc` (20), `firmware/main/hal/maipai_setupqr.cc` (18), `firmware/portal/maipai_wifi_configuration_ap.cc` (15), `firmware/main/Kconfig.projbuild` (13), `firmware/main/hal/hal_mcp.cpp` (12), `firmware/CMakeLists.txt` (9), `firmware/main/hal/maipai_tailnet.cc` (9), `firmware/main/hal/board/stackchan_display.cc` (8), `firmware/main/hal/maipai_setupqr_core.h` (8), `firmware/main/hal/hal.cpp` (7), `firmware/main/hal/maipai_linkpair.cc` (7), `firmware/portal/maipai_portal_core.h` (7), `firmware/main/hal/board/stackchan.cc` (6), `firmware/main/hal/maipai_linkpsk.h` (6), `firmware/portal/maipai_improv.cc` (6), `firmware/portal/maipai_provision.cc` (6), `firmware/main/hal/maipai_linkpsk.cc` (5), `firmware/main/hal/maipai_setupqr.h` (5), `firmware/portal/maipai_portal_page.h` (5), `firmware/portal/portal.cmake` (5) and 105 more.

## Patches

97 of 639 patches in apply order.

| Patch | File name | Touches |
|---|---|---|
| patch `002` | 002-nvs-websocket-no-ota | Kconfig.projbuild, application.cc |
| patch `005` | 005-disable-registry-mqtt | view.h, hal_ezdata.cpp |
| patch `008` | 008-additional-ca-bundle | Kconfig.projbuild |
| patch `003` | 003-stackchan-kconfig | Kconfig.projbuild |
| patch `001` | 001-server-url-empty | Kconfig.projbuild |
| patch `004` | 004-configurable-sntp-empty | Kconfig.projbuild, hal_network.cpp |
| patch `003` | 003-persistent-websocket | protocol.cc, protocol.h, websocket_protocol.cc, websocket_protocol.h |
| patch `018` | 018-hello-token-handoff | websocket_protocol.cc |
| patch `077` | 077-silent-link-closes | websocket_protocol.cc |
| patch `023` | 023-wifi-saved-networks-tools | hal_mcp.cpp |
| patch `075` | 075-offline-mode | hal_bridge.h, stackchan.cc, hal_io_expander.cpp, application.cc and 3 more |
| patch `143` | 143-offline-label-after-45-s | websocket_protocol.cc |
| patch `P01` | P01-portal-page | maipai_portal_core.h, maipai_portal_page.h |
| patch `P02` | P02-portal-routes | CMakeLists.txt, maipai_wifi_configuration_ap.cc, portal.cmake |
| patch `P03` | P03-portal-protect | CMakeLists.txt, stackchan_display.cc, maipai_wifi_configuration_ap.cc |
| patch `P04` | P04-portal-language | CMakeLists.txt, maipai_face.cc, maipai_wifi_configuration_ap.cc |
| patch `P05` | P05-portal-wire | CMakeLists.txt, Kconfig.projbuild, stackchan.cc, hal_network.cpp and 1 more |
| patch `TN01` | TN01-travel-private-network | CMakeLists.txt, CMakeLists.txt, Kconfig.projbuild, hal.cpp and 5 more |
| patch `TN02` | TN02-travel-hub-route | websocket_protocol.cc |
| patch `TN03` | TN03-travel-portal-fields | maipai_portal_core.h, maipai_portal_page.h, maipai_wifi_configuration_ap.cc |
| patch `TN04` | TN04-travel-memory-freeing | sdkconfig.core.defaults |
| patch `TN06` | TN06-travel-trust-root | travel-roots.pem, sdkconfig.tailnet.defaults |
| patch `TN07` | TN07-travel-review-fixes | CMakeLists.txt, maipai_portal_core.h, maipai_wifi_configuration_ap.cc |
| patch `U04` | U04-network-test | Kconfig.projbuild, hal_mcp.cpp, maipai_more.cc, maipai_nettest.cc and 5 more |
| patch `TC01` | TC01-remote-token-gate | hal_mcp.cpp, maipai_games.cc, maipai_listen.cc, maipai_remote.cc and 4 more |
| patch `FM03` | FM03-remote-second-floor | hal_mcp.cpp, maipai_remote.cc, maipai_remote.h, maipai_remote_core.h |
| patch `RM01` | RM01-wifi-roam-weak-signal-scan | hal.cpp, maipai_roam.cc, maipai_roam.h, maipai_roam_core.h |
| patch `RM02` | RM02-wifi-roam-move-to-stronger-ap | CMakeLists.txt, wifi_roam.cmake, wifi_roam_block.inc |
| patch `RM03` | RM03-travel-guard-no-saved-off | maipai_tailnet.cc |
| patch `RM04` | RM04-travel-follow-hub-relay-region | maipai_tailnet.cc, maipai_tailnet_core.h |
| patch `RM05` | RM05-travel-prefer-private-route-hook | maipai_tailnet.cc, maipai_tailnet.h, maipai_tailnet_core.h, websocket_protocol.cc |
| patch `RM06` | RM06-setup-hotspot-named-stackchan | maipai_portal_core.h, wifi_board.cc |
| patch `RM07` | RM07-setup-page-stays-open-for-several-networks | maipai_portal_core.h, maipai_portal_page.h, maipai_wifi_configuration_ap.cc |
| patch `SF01` | SF01-time-helper-lock-and-remote-safety | stackchan_display.cc, hal_mcp.cpp, maipai_face_track_core.h, maipai_facedet.cc and 17 more |
| patch `SF02` | SF02-hello-gate-switches-banner-and-light-safety | stackchan_display.cc, hal_io_expander.cpp, hal_mcp.cpp, maipai_banner.cc and 9 more |
| patch `SF05` | SF05-pairing-cover-line-break | stackchan_display.cc |
| patch `SF20` | SF20-link-key-schedule-core | maipai_linkkey_core.h |
| patch `SF21` | SF21-link-key-curve-and-storage | Kconfig.projbuild, hal_mcp.cpp, maipai_linkpsk.cc, maipai_linkpsk.h |
| patch `SF33` | SF33-link-psk-tls-client | CMakeLists.txt, maipai_linkpsk.cc, maipai_linkpsk.h, maipai_linkurl_core.h and 3 more |
| patch `SF35` | SF35-link-pairing-unit | hal_mcp.cpp, maipai_linkpair.cc, maipai_linkpsk.h, maipai_pairx_core.h |
| patch `SF36` | SF36-setup-idle-timeout | app_setup.cpp, app_setup.h |
| patch `SF49` | SF49-task-supervisor-and-reconnect | maipai_reconnect_core.h, maipai_super.cc, maipai_super.h, maipai_super_core.h and 3 more |
| patch `SF57` | SF57-network-test-host-only-and-time-zone-when-unpaired | Kconfig.projbuild, app_setup.cpp, maipai_more.cc, maipai_tz.cc and 1 more |
| patch `SF64` | SF64-faster-reconnect-schedule | maipai_reconnect_core.h |
| patch `SF68` | SF68-away-notice-30s-and-event | websocket_protocol.cc |
| patch `SF71` | SF71-reconnect-delay-resets-after-a-held-handshake | maipai_reconnect_core.h, websocket_protocol.cc |
| patch `SF96` | SF96-cloud-brain-test-image-kind | Kconfig.projbuild, maipai_cloudtest.cc, maipai_cloudtest.h, maipai_daily.cc and 5 more |
| patch `SF98` | SF98-leave-hosted-and-brain-route | hal_mcp.cpp, maipai_hosted.cc, maipai_hosted.h, maipai_hosted_core.h and 3 more |
| patch `SF99` | SF99-cloudtest-roots-clock-and-host-link | CMakeLists.txt, maipai_cloudtest.cc, maipai_cloudtest.h, maipai_hosted.cc and 2 more |
| patch `SF105` | SF105-review-fix-pairing-key-checks-and-confirm | maipai_linkpair.cc, maipai_pairx_core.h |
| patch `UX20` | UX20-hosted-link-removed-notice | maipai_brain_notice.h, maipai_brain_notice_core.h |
| patch `SF100` | SF100-leave-hosted-shows-the-notice-screen | maipai_hosted.cc |
| patch `UX20b` | UX20b-notice-console-line | maipai_brain_notice.h, maipai_brain_notice_core.h |
| patch `SF128` | SF128-sealed-tailnet-key-and-link-key-alone-keeps-plain-link | maipai_linkpair.cc, maipai_linkpsk.cc, maipai_linkpsk.h, maipai_lock_gate_core.h and 3 more |
| patch `SF129` | SF129-walls-by-name-and-link-encrypted-read-side | maipai_pages_unit.cc, maipai_tailnet.cc |
| patch `SF130` | SF130-first-frame-link-proof | maipai_linkproof_core.h, maipai_linkpsk.cc, maipai_linkpsk.h, websocket_protocol.cc |
| patch `SF131` | SF131-pairing-message-and-event | maipai_linkpair.cc, maipai_lock_gate_core.h |
| patch `SF132` | SF132-pairing-codes-waiting-and-link-proof-word | maipai_linkpair.cc, maipai_linkpsk.h, maipai_tailnet.cc, websocket_protocol.cc |
| patch `SF133` | SF133-proof-rejected-stops-the-reconnect-loop | maipai_version.cc, websocket_protocol.cc |
| patch `SF135` | SF135-time-source | hal_mcp.cpp, hal_network.cpp, maipai_timesrc.cc, maipai_timesrc.h and 2 more |
| patch `SF136` | SF136-host-discovery-by-mdns | hal.cpp, maipai_hostfind.cc, maipai_hostfind.h, maipai_hostfind_core.h and 1 more |
| patch `SF137` | SF137-captive-portal | maipai_captive_core.h, maipai_wifi_configuration_ap.cc |
| patch `SF138` | SF138-hotspot-qr-cover | stackchan.cc, maipai_setupqr.cc, maipai_setupqr.h, maipai_setupqr_core.h and 1 more |
| patch `SF139` | SF139-provisioning-record | hal.cpp, maipai_prov_core.h, maipai_provision.cc, maipai_wifi_configuration_ap.cc and 1 more |
| patch `SF140` | SF140-improv-serial | maipai_improv.cc, maipai_improv_core.h, maipai_wifi_configuration_ap.cc, portal.cmake |
| patch `SF141` | SF141-setup-state-machine | maipai_hostfind.cc, maipai_linkpair.cc, maipai_setupqr.cc, maipai_setupstate.cc and 3 more |
| patch `SF142` | SF142-install-record-paired-and-character | maipai_provision_face.cc, maipai_prov_core.h, maipai_provision.cc |
| patch `SF143` | SF143-install-record-token | maipai_prov_core.h, maipai_provision.cc |
| patch `SF144` | SF144-adoption-screens | stackchan.cc, maipai_setupqr.cc, maipai_setupqr.h, maipai_setupstate_core.h and 1 more |
| patch `SF145` | SF145-wifi-only-setup-page | maipai_face.cc, maipai_portal_core.h, maipai_portal_page.h, maipai_wifi_configuration_ap.cc |
| patch `SF146` | SF146-change-wifi-row | stackchan_display.cc, maipai_setupqr.cc, maipai_setupqr.h |
| patch `SF147` | SF147-three-setup-screens | stackchan.cc, hal.cpp, hal_mcp.cpp, maipai_setupqr.cc and 5 more |
| patch `SF148` | SF148-remove-digit-pairing | maipai_linkpair.cc |
| patch `SF149` | SF149-no-hotspot-unless-adopted | stackchan.cc, maipai_setupqr.cc, maipai_setupqr_core.h |
| patch `SF150` | SF150-early-first-screen-and-unplug-cases | hal.cpp, maipai_setupqr.cc, maipai_setupqr.h, maipai_setupqr_core.h |
| patch `SF151` | SF151-early-screen-log | maipai_setupqr.cc |
| patch `SF152` | SF152-setup-lines-at-warning-level | maipai_setupqr.cc |
| patch `SF153` | SF153-early-adopting-screen | maipai_setupqr.cc, maipai_provision.cc |
| patch `SF154` | SF154-wire-the-kit-screens | maipai_setupqr.cc, maipai_setupqr_core.h, maipai_wifi_configuration_ap.cc |
| patch `SF155` | SF155-computer-on-the-port | maipai_setupqr.cc, maipai_setupqr_core.h |
| patch `SF156` | SF156-record-skips-first-run-quiet-banner | stackchan_display.cc, maipai_firstrun_wire.cc, maipai_setupqr.cc, maipai_setupqr_core.h and 2 more |
| patch `SF157` | SF157-wait-adopt-screen-and-setup-lights | hal_bridge.h, stackchan_display.cc, hal_io_expander.cpp, maipai_setupqr.cc and 1 more |
| patch `SF158` | SF158-unadopted-wifi-scan-over-cable | Kconfig.projbuild, hal.cpp, maipai_improv.cc, maipai_improv_core.h and 1 more |
| patch `SF159` | SF159-adopting-approval-captions-on | maipai_setupqr.cc |
| patch `SF160` | SF160-no-forced-draw-on-main-and-light-log | maipai_setupqr.cc |
| patch `SF161` | SF161-scan-uses-the-idle-station | maipai_improv.cc |
| patch `SF162` | SF162-scan-guard-asks-the-hotspot | maipai_improv.cc |
| patch `SF163` | SF163-cable-scan-on-by-default | Kconfig.projbuild, maipai_improv.cc |
| patch `SF164` | SF164-adopting-screen-on-installer-start | maipai_setupqr.cc, maipai_improv.cc, maipai_improv_core.h |
| patch `SF165` | SF165-face-problem-never-discards-record | maipai_face_core.h, maipai_provision_face.cc, maipai_provision.cc |
| patch `SF235` | SF235-adoption-cover | hal_bridge.h, stackchan_display.cc, stackchan_display.h, maipai_capture.cc and 2 more |
| patch `SF236` | SF236-websocket-handover | websocket_protocol.cc |
| patch `NR01` | NR01-net-path-core | maipai_netpath_core.h |
| patch `NR02` | NR02-net-path-check | maipai_diag.cc |
| patch `ID01` | ID01-pairing-record-owner | maipai_ident_pairing.cc, maipai_ident_pairing.h, maipai_linkpsk.cc |
| patch `ID02` | ID02-host-address-owner | maipai_hostfind.cc, maipai_ident_host.cc, maipai_ident_host.h |
| patch `SF296` | SF296-network-receive-task-above-the-audio-tasks | maipai_guard.cc |

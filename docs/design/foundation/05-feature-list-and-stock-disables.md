# Feature list in tiers, and what the stock firmware does that we switch off

Placement: unit (planning). Parent: [00-overview-and-phases.md](00-overview-and-phases.md). Layers: 0 base, 1 foundation, 2 voice, 3 body, 4 face and screen, 5 extras.
Patches named here are the tested logic each feature ports from. Scope rule (AGENTS.md): if Home does it, the robot connects to Home instead.

## Tiers

- **Essential**: without it the robot is not safe, private or fixable. Built and proven first. Never switched off in a release.
- **Core**: what makes it a useful private voice robot on its own. On in every release.
- **Nice**: makes it pleasant. On by default, one switch each, may be off in a lean image.
- **Fancy**: show pieces. One switch each, come back last, stay off in the released image when they fail a gate.

## Essential

| Feature | Why the owner wants it | Layer | Ports from |
|---|---|---|---|
| Nothing leaves the home (off list below) | the promise of the product | 0 | 001, 002, 004, 005, 098, 155, 157, 158, S01 |
| Signed wireless update from the paired host | fix the robot without a cable | 1 | 159, SF25, SF37, SF41 |
| First-boot trial and rollback | a bad update cannot brick it | 1 | 160, FM01, SF219 |
| Crash dump kept and fetched, boot reason, restart guard | we can see why it crashed and it stops crash loops | 1 | FM02, SF200, SF218, SF04, SF49 |
| Memory report every minute | catch leaks before a crash | 1 | SF232, SF234, SF237 |
| USB adoption, Wi-Fi setup, pairing key | a new robot gets on Wi-Fi and finds its host | 1 | SF140 to SF149, SF33, SF35 |
| Host link with reconnect | it talks only to its own host | 1 | 003, 018, SF64, SF236 |
| Hard mute and full quiet with cues that cannot be hidden | the mic is provably off | 2 | 106, 107, SF02 |
| Camera-on and listening cues on the code path that opens them | no capture without a cue | 2, 4 | 106, SF02, NX05 |
| Movement limiter and arbiter | it never moves when held, tipped or listening | 3 | ML01, ML02, SF28, SF31, SF39 |
| Stall guard and servo wear limits | the servos last | 3 | stock servo layer, 038 |

## Core

| Feature | Why the owner wants it | Layer | Ports from |
|---|---|---|---|
| Wake word, voice turn, follow-up | talk to it hands free | 2 | 030, 016, 014, 034, 068 |
| Stop word, stop while speaking | stop it by voice at once | 2 | 049, 061, 094 |
| Offline label and offline phrases | says plainly when the host is away | 2 | 075, 143 |
| Core sounds and sound policy, quiet hours | gentle at night | 2 | 115, 116, 117, T02 |
| On-robot timers and alarms (ring with the host off) | a timer must never be lost | 3 | 090 to 094, F06 |
| Touch: tap, head pet, swipe | it reacts when touched | 3 | 047, 048, 056, 080, C03 |
| Battery status and the low-battery ladder | it warns before it dies | 3 | C01, ML01 bands |
| Lock | children cannot change settings | 3 | LK01 to LK03, SF13, SF16 |
| Kit face with blink, gaze, speaking mouth | it looks alive | 4 | SF228a to d, SF229, SF238, SF245 to SF248 |
| Thinking cue, clock face, timer countdowns | the screen says what is going on | 4 | F04, F05, F06 |
| Control sheet, settings pages, banner strip | change things on the robot itself | 4 | P10 to P13, UI16, UI17, N01, FI01 |
| Reset on the robot | give it away safely | 4 | features.md reset rows |

## Nice

| Feature | Why the owner wants it | Layer | Ports from |
|---|---|---|---|
| Little dance by voice and button | fun on request | 5 | 020, SF51, MD01 |
| Idle motion (off by default) | lively when wanted, still when not | 3 | 037, L04, Y01 |
| Speaking sway, word reactions | feels attentive | 3, 5 | U02 |
| Time-of-day faces, captions, speech bubble | readable for guests | 4 | F02, F03, TA04, FI05 |
| Face looks and colors | make it yours | 4 | F01, SF58 |
| Travel network (private relay) | works away from home | 5 | TN family, RM01 to RM07 |

## Fancy

| Feature | Why the owner wants it | Layer | Ports from |
|---|---|---|---|
| Music dance ladder on the beat | dances to the room's music | 5 | V03, MD01 to MD03, SF14 |
| Games | play on the robot | 5 | G01 to G03, GM01 to GM06, UI12, UI13, SF72 |
| Overlays and screen effects | weather and party looks | 5 | TA03, O01 to O03, UX03b |
| Kit faces beyond the base kit, emotion motion | many characters | 5 | SF190, SF191, SF197 to SF204 |
| Face seek and track (camera) | turns to look at you | 5 | S10 to S14, FD01 to FD04, SF55, NX06 |
| Talk-over with echo canceling | interrupt it while it talks | 2 (switch) | SF15, SF18, SF22, SF29, SF34 |

Not built here (Home does it or it is dropped): weather, calendars, briefings, per-person voice, memory, photo storage, sound direction,
Bluetooth, picture faces (removed by SF209), any outside service.

## Stock behavior to switch off or replace

From the stock tree in `~/esp/stackchan-rebuild/main-ref` and the patches. "Proof" is the check that shows it stays off.

| Stock behavior | Where | Our answer | Patches | Proof |
|---|---|---|---|---|
| Backend server address with a fixed public default | `Kconfig.projbuild` `STACKCHAN_SERVER_URL`; `hal_account.cpp`, `hal_app_center.cpp`, `hal_ws_avatar.cpp` | empty until the installer sets the paired host | 001 | `scripts/stackchan-egress-proof.sh`; no address string in the image |
| Activation check and activation code screen | `Application::ActivationTask`, `CheckNewVersion` in the nested voice base | skipped; websocket from saved settings | 002, `STACKCHAN_OTA_CHECK=n` | boot log has no activation line; `MAIPAI_CLOUDTEST` never in a release kind |
| Vendor firmware update check and download | `hal_ota.cpp`, `utils/ota/ota.c`, `OTA_URL` (both trees) | empty address; only the signed update from the paired host | 155, 158, 159 | update refuses any other address (SF40); signature test |
| Install from any address, screenshot to any address, asset download address tools | `hal_mcp.cpp` | removed | 155 | tool list has none of them |
| Registry and data service with MQTT broker | `hal_ezdata.cpp` | not built; MQTT client dropped | 005, S01 | CMake filter excludes `hal_ezdata`; no broker name in the image |
| Account and app center | `hal_account.cpp`, `hal_app_center.cpp`, app center app | not built | 097, CMake filter | same filter |
| Direct radio remote between robots | `hal_espnow.cpp`, `app_espnow_ctrl` (writes the servos) | not built | CMake filter | servo door check would fail if it came back |
| Bluetooth transport, phone app setup, BLE dance and avatar JSON | `hal_ble.cpp`, `utils/bleprph`, `app_dance` | off; setup is USB adoption and the hotspot | 098, P05, `CONFIG_BT_ENABLED=n` | sdkconfig check |
| Stock apps and launcher (avatar, dance, setup servo calibration, template) | `apps/app_*` | not built; boot straight to the voice agent | 097 | CMake filter |
| Public time servers | `hal_network.cpp` SNTP | off; time from the paired host only | 004, SF135 | no SNTP server name in the image |
| Public certificate roots (about 140) | mbedTLS bundle | one dead placeholder root; travel adds exactly one | 157, TN06 | bundle size check |
| Avatar socket picture decoding | avatar channel | removed (the robot never shows those frames) | 099-no-jpeg | no JPEG decoder linked |
| Camera explain address (posts a picture to a set address) | `stackchan_camera.cc` | no tool sets it; host-bound only | 155 | tool list |
| 4G board support and cellular events | board list, `hal_network.cpp` modem events | Wi-Fi board only | 099-wifi-only, 158 | build kinds |
| Activation and vendor sounds | assets | dropped | 099-wifi-only | asset list |
| CJK fonts and emoji | assets | dropped (accented Latin kept, UX07a to c) | 096 | partition size |
| Stock status bar with clock and battery | `apps/common/status_bar` | our banner strip | N03, N01 | `MAIPAI_STOCK_STATUS_BAR=n` |
| Network test that probed vendor servers | stock network test | reads only what the robot holds; host runs the real test | U04, SF57 | no vendor host string |
| Stock drawn face looks | avatar decorators | kit face only | SF215, SF239, SF243 | no style tool |
| Idle head movement on at boot | `idle_motion.h` added by default | off by default, a saved choice | 037 | `self.motion.status` owner idle only when chosen |
| Every module writing the servos itself | modifiers, MCP tools, seek | one arbiter | this design (10) | `scripts/servo-door-check.sh` |
| Wake word path that assumed a closed channel | wake invoke in the voice base | wake acts on the persistent socket | 003, 068 | voice bench |
| Log level info, IPv6 | sdkconfig | WARN, off | S01 | 47 KB and 25 KB of flash back |

Layer 0 is this table applied with nothing of ours added. It must build, and the egress proof must pass on it, before layer 1 starts.

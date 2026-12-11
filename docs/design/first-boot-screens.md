# Setup screens (design)

Status: DESIGN, revised 2026-11-20 (owner: the robot has exactly three setup screens). Drawn in the kit of `unit-ui-kit.md`. Not built, not run on a unit. The firmware track owns the states, the Wi-Fi hotspot and the QR (LVGL `lv_qrcode`, the one QR implementation); this note fixes what the unit draws and the words.

## What was wrong

The old first-boot screen said "Connecting to Wi-Fi..." while the robot waited, wrapped the address mid-URL, was cramped, and then, in b136, had too much text and two status lines drawn over each other. Pairing digits, rings, a code box and a URL line made it worse. All of those are removed.

## The three screens (owner's final list, 2026-11-20)

| # | Screen | When | Shows | Moves |
|---|---|---|---|---|
| 1 | Connect to Wi-Fi | an adopted robot without working Wi-Fi, or Settings > Wi-Fi > Change Wi-Fi | the title "Set up Wi-Fi" (screenTitle), a big QR (a Wi-Fi join code with a random WPA2 password, so a phone joins in one scan), the caption "Scan to join" (screenCaption) and the network name as a chip. Nothing else: no code, no URL. A failed join returns here with at most one short added line, "Try again" | nothing |
| 2 | Adopting | the host is setting the robot up | the title "Setting me up" (fixed), one calm progress ring (or bar) and, as the caption, the current step: "Joining your Wi-Fi...", "Finding your computer...", "Getting my face..." (the first step's caption is "Getting started..."); it ends in the regular face screen with a hello | the ring only, gentle: the arc grows a few pixels a step, 4 steps a second at most |
| 3 | Connect to computer | no computer is doing the setup | a big title at the top ("Start setup", or "Finish setup" when an adoption was in progress), a big USB graphic (plug, cable and port, from shapes), and under it a calmer instruction line ("Plug me into your computer", or "Open the dashboard on your computer" for finish) | the plug is plugged in: it starts small and far, grows toward the viewer with ease-out over 600 to 900 ms, clicks in at full size (a 2 px bounce and a soft highlight on the port), holds, fades and loops; plug and port only; still in quiet mode |

Firmware (SF147, placeholders today): from Settings > Wi-Fi > Change Wi-Fi, screen 1 also shows a small Cancel button (48 px hit area, secondary pill, top right); the adopting placeholder has one caption, "Setting me up...", and a quarter-arc ring turning once in 2 s, so the four captions of this design are the richer option and the single caption is the fallback. A failed join goes back to screen 1 with no error screen.

Every other case shows the regular face screen, never another setup screen. Removed from the design: pairing-digit screens, separate error screens, the code box, the URL line, the Wi-Fi bars icon.

## Layout (320 by 240, kit tokens, 8 px grid)

- **Connect to Wi-Fi:** the 20 px title in a 32 px top bar; the QR on a card, 152 px with a white quiet zone of 4 modules; "Scan to join" in 20 px under it; the network name as a 16 px chip beside or under it. The renderer proves the exact fit and the sheet shows it.
- **Adopting:** the ring, 128 px, centered above the caption; the caption in 20 px; ring color accent over accent deep.
- **Connect to computer:** the USB graphic about 128 px wide above two short lines: a 20 px title ("Start setup" or "Finish setup") and a 20 px calmer instruction line in the text2 color ("Plug me into your computer", or "Open the dashboard on your computer" which breaks between words into two rows at 20 px or falls back to 16 px; the renderer proves the fit).

Title and caption: every screen follows the screenTitle and screenCaption rule of `unit-ui-kit.md`. Strings are split into title and caption keys; the table below lists the setup screens' keys, and the build adds the same split for the system screens.

## Strings (six languages; en and es are written for use, fr, de, pt and it are drafts for a speaker to read, like `i18n_family.py`)

This table is written without accents so it stays a plain file; the unit strings use the real accents. Every string is at most 24 characters; the renderer proves each fits its row.

| Key | en | es | fr | de | pt | it |
|---|---|---|---|---|---|---|
| wifi_title | Set up Wi-Fi | Configurar Wi-Fi | Configurer le Wi-Fi | WLAN einrichten | Configurar o Wi-Fi | Imposta il Wi-Fi |
| wifi_scan | Scan to join | Escanea para unirte | Scannez pour joindre | Zum Verbinden scannen | Escaneie para entrar | Scansiona per unirti |
| wifi_retry | Try again | Intentalo de nuevo | Reessayez | Nochmal versuchen | Tente de novo | Riprova |
| adopt_title | Setting me up | Preparandome | Je me prepare | Ich richte mich ein | Me preparando | Mi preparo |
| step_start | Getting started... | Empezando... | Je demarre... | Es geht los... | Comecando... | Si parte... |
| step_setup | Setting me up... | Preparandome... | Je me prepare... | Ich richte mich ein... | Me preparando... | Mi preparo... |
| step_wifi | Joining your Wi-Fi... | Uniendome a tu Wi-Fi... | Connexion au Wi-Fi... | Verbinde mit dem WLAN... | Entrando no Wi-Fi... | Mi collego al Wi-Fi... |
| step_find | Finding your computer... | Buscando tu ordenador... | Je cherche l'ordinateur... | Suche deinen Computer... | Procurando o computador... | Cerco il computer... |
| step_face | Getting my face... | Preparando mi cara... | Je prepare mon visage... | Mein Gesicht kommt... | Preparando meu rosto... | Preparo la mia faccia... |
| usb_start_title | Start setup | Empezar | Commencer | Einrichtung starten | Comecar | Inizia |
| usb_start_line | Plug me into your computer | Conectame a tu ordenador | Branchez-moi a l'ordinateur | Steck mich an den Computer | Ligue-me ao computador | Collegami al computer |
| usb_finish_title | Finish setup | Terminar | Terminer | Einrichtung beenden | Terminar | Finisci |
| usb_finish_line | Open the dashboard on your computer | Abre el panel en tu ordenador | Ouvrez le tableau de bord sur l'ordinateur | Offne das Dashboard am Computer | Abra o painel no computador | Apri la dashboard sul computer |
| hello | Hello, I'm {name} | Hola, soy {name} | Bonjour, je suis {name} | Hallo, ich bin {name} | Ola, eu sou {name} | Ciao, sono {name} |

## The robot's Wi-Fi page (the phone side)

Decision (owner, with firmware, 2026-11-20): the page has **no setup code field**. The hotspot is WPA2 with a random password carried inside the QR (`WIFI:T:WPA;S:stackchan-XXXX;P:...;;`), so only someone who scanned the robot's screen can reach the page. The page asks only for the Wi-Fi name and the password: a "Networks" list (strongest first, lock icon, a tap fills the name) ending with "Other network" (reveals Network name), Password with a Show button, Connect, and one status line (Connecting, Connected. You can close this page., Wrong password, Can't find that network, Could not connect. Try again.). No code, no host, name, key, hub or Finish; an unadopted robot has no page and no hotspot. No code is shown anywhere. The review sheet draws a mock next to screen 1.

## Cost (measured per screen in the review sheet)

Entry frame at most 100 ms one-off; screens 1 and 3 are static, screen 2 moves only the ring (per-frame pixels measured against 6,500 mean and 16,000 worst); objects at most 12 per screen; no bitmaps; the QR is drawn by `lv_qrcode`. The numbers come from the renderer's `timeit` and `diffbegin`, not from this note.

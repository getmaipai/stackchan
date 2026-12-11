# Provisioning record (install-time setup)

One record, written into the robot's NVS partition together with the firmware, so the robot boots already on Wi-Fi and
pointed at its host: no hotspot, no typing. The firmware side is `maipai_prov_core.h` and `maipai_provision.cc` (patch
SF139). The installer side is `scripts/provision-nvs.py`. The key names below are the one definition both read.

## The record

NVS namespace `mp_prov`. Strings are UTF-8 without control characters.

| Key | Type | Meaning | Rule |
|---|---|---|---|
| `ver` | u8 | record version | 1. Missing: there is no record. |
| `ssid0` to `ssid2` | string | Wi-Fi network names | 1 to 32 bytes. `ssid0` is required. Fill them in order. |
| `pass0` to `pass2` | string | Wi-Fi passwords | 8 to 63 characters, or empty for an open network. |
| `host` | string | the computer that runs the host program | `host`, `host:port` or `ws://host:port`. Port 8765 when missing. Optional: without it the robot finds the host by itself (host-find). |
| `name` | u8 | the robot's name, the index the name step saves | 0 to 6. Optional. |
| `lang` | string | language | `en` or `es`. Optional. |
| `hub` | string | the hub's private (travel) address | optional; needs `tskey` |
| `tskey` | string | the travel key (starts with `tskey-`) | optional; needs `hub` |
| `pairkey` | blob | the link key K, exactly 32 bytes | optional. Made by the host's CSPRNG (`secrets.token_bytes(32)`); the host stores the same K for this robot's id. |
| `token` | string (131) | the pairing token the host issued (saved as `websocket/token`) | optional; letters, digits, `-`, `_`, `.`. Erased from the record after applying. |
| `mode` | u8 | the brain route: 0 Home, 1 own servers, 2 set one up for me, 3 hosted | optional |
| `kit_recipe` | string (25) | the kit recipe name | optional; 1 to 24 ASCII letters, digits or `-`. Valid only with all three other kit keys. |
| `kit_ids` | string (64) | 13 part ids in shelf order | optional; decimal ids 0 to 255 joined by commas, no spaces. Valid only with all three other kit keys. |
| `kit_pal` | string (128) | 17 RGB colors in kit slot order | optional; six hex digits per color joined by commas, no `#` or spaces. Uppercase hex is accepted. Valid only with all three other kit keys. |
| `kit_ver` | u8 | the kit pack version byte | optional; 1 to 11 for this unit. Valid only with all three other kit keys. |
| `finish` | u8 | 1: the installer asked every first-run question, so the first-run screens do not run | optional; needs `name`, `lang` and `mode`. The host wizard must show the privacy notice itself. |
| `done` | u8 | the firmware sets this to 1 after it applied the record | never written by the installer |
| `adopting` | u8 | the firmware sets this to 1 when it applies the record: the adoption is in progress | cleared when the host calls the tool `self.adoption.finish` after the first paired connection (and the kit face); the robot shows "Setting me up..." meanwhile, at most 10 minutes |

## What the firmware does at boot

1. No `ver`, or `done` is 1: nothing happens.
2. The record is checked (the same rules as the table; `maipai_prov_core.h`). A bad record is not applied at all. The
   robot prints one plain line on the serial port ("Setup record network 1 has a password of 5 characters; a Wi-Fi
   password is 8 to 63 characters, or empty for an open network.") and opens the normal setup hotspot, so a mistake in
   the record never leaves a robot with no way in.
3. A good record is written into the places the firmware already reads: the saved Wi-Fi networks (the same list the setup
   page fills), `websocket/url` (typed form: no found-mark, so it wins over host-find), the first-run `lang` and `name`,
   and the travel key and hub address through the same check the setup page uses. Then `done` = 1.
4. The optional kit group is checked after the rest of the record. If one or more kit keys are present but the group is incomplete or invalid, the firmware logs the reason and ignores all four kit keys. The rest of the record still applies. With a valid group, the recipe ids and palette are saved as `mp_char/ids` and `mp_char/pal`, the same values used by `self.character.set` with save. The kit recipe name and version identify the submitted pack; the unit composes the saved ids and palette with the installed kit. The base kit install runs first when no kit is in the store. A valid saved recipe with no kit selects the existing kit-only install path, then the normal after-boot recipe compose runs. If no kit keys are present, the unit composes Stock as usual.
5. The first-run screens still run: language and name are saved the way those steps save them, and the steps that need a person (privacy, brain) wait for one.

Reset (Quick settings, Reset, hold 3 s) erases every saved namespace except the head and radio calibrations (`maipai_reset_core.h`, `mrc_keep_namespace`). `mp_prov` is not kept, so the record does not come back. An installer that
wants it again writes the image again.

## Writing it

```
python3 scripts/provision-nvs.py --ssid HomeNet --pass 'correct-horse' --host 192.0.2.10 --name 6 --lang en --out record.csv
python3 scripts/provision-nvs.py ... --image record.bin    # also builds the image with ESP-IDF's nvs_partition_gen.py
```

The image goes to the `nvs` partition (offset 0x9000, size 0x4000) in the same flashing step as the firmware.
The partition is not encrypted: the Wi-Fi password is stored the way the setup page stores it. Treat the image like
the password it holds.

## Rules for changing it

Additive only. A new optional key keeps `ver` 1. A change that makes an old record mean something else raises `ver`;
a firmware that does not know the version refuses it with a plain line.

## Facts for an installer (host side)

**Partition table** (`firmware/partitions.csv`, 16 MB flash, dio, 80m): `nvs` 0x9000 size 0x4000; `otadata` 0xd000; `phy_init` 0xf000; `ota_0` 0x20000 size 0x4f0000; `ota_1` after it; `assets` (spiffs) 0xA00000 size 0x5F0000; `coredump` 0xFF0000. The record image is made with ESP-IDF's nvs_partition_gen (CSV: `key,type,encoding,value`, first row `mp_prov,namespace,,`; image size 0x4000, NVS format version 2, the tool's default). `scripts/provision-nvs.py` is the reference writer; a Python host may import its `validate()` and `csv_text()`. Max lengths are in the record table above.

**First-flash files** (from `flasher_args.json` of a build): bootloader 0x0, partition table 0x8000, ota data 0xd000 (`ota_data_initial.bin`), app 0x20000 (`maipai-stackchan.bin`), assets 0xA00000 (`generated_assets.bin`), plus the record image at 0x9000. Flash mode dio, 80 MHz, 16 MB. `scripts/release.sh` makes the signed folder: the images, `flash-manifest.json` (parts with offset, file, SHA-256; signed; schema pinned in the spec, built by `host/maipai_body/bodies/stackchan/firmware/flash_manifest.py`), a detached signature over the app (`.sig`), the update header and its signature (`.hdr`, `.hdr.sig`), `unit-version.json`, and the public key. The web flasher (`flasher/`, `trusted-keys.json`) checks every SHA-256 and the signature before it writes. The record image is not part of a release: the installer adds it as one more part at 0x9000, after the signed parts verify. Writing 0x9000 replaces the whole nvs partition, which is right for a fresh robot and erases pairing on an existing one.

**USB ids:** the robot's own USB port is the ESP32-S3 built-in USB Serial/JTAG, vendor 0x303A (Espressif), product 0x1001, product name "USB JTAG/serial debug unit". Measured on the bench unit in app mode (`ioreg`). ROM download mode on the same port is documented by Espressif as the same ids; not measured here. Serial device on macOS: `/dev/cu.usbmodem*`.

**Improv:** the vendor RPC 0xF0 (host, name digit, language) is described in `docs/design/hotspot-setup.md`. ESP Web Tools manifest: a standard `manifest.json` with `builds[0].chipFamily` "ESP32-S3", `improv: true`, and the parts above. Improv runs only while the setup hotspot is open on a shipped-kind image.

**What a provisioned robot does at boot:** it skips the hotspot (a saved network exists, so the normal Wi-Fi connect runs; the hotspot opens only if joining fails) and opens the host connection as soon as the network is up, to `websocket/url`. With `host` empty it searches by mDNS (host-find). The robot does not advertise itself on the network (no mDNS service of its own). The host's "Found a robot" must come from the robot's own connection arriving at the host, not from a robot announcement.

## Install = setup: a robot that boots paired and finished (patch SF142)

`scripts/make-provisioning-image.py spec.json --out nvs.bin` makes the whole record from one JSON file (keys and an example
are at the top of the script). Same input gives the same bytes. It checks every field the way the robot does and prints field
names only, never a value; it leaves no CSV behind unless `--csv` is given (that file holds the secrets).

**Paired from the first connection.** The pairing key K is written to `mp_link/k` with `enc` 0, exactly what a normal pairing
leaves (docs/design/link-proof.md). There is no separate "proven" flag: a unit that holds K sends its link proof in the first
frame of every connection, so the host's plain-link proof check works from the first connection. The USB cable stands in for the
six-digit step (possession of the cable proves possession of the robot). The link stays plain until the encrypted link is
switched on, as after a normal pairing. The host stores the same K under the robot's id (the lowercase MAC the proof carries);
the robot needs no host identity of its own.

**Secrets.** After the record is applied the firmware erases `pairkey`, `tskey` and the `pass` keys from `mp_prov` (they now live
only where the firmware reads them), and clears its memory copy. Nothing prints a key, password or address of a secret. Nothing
reads `mp_prov` over the network: no tool, event or page returns it. The Wi-Fi password and K sit in the unencrypted nvs
partition like every other saved value on the robot; the image is as secret as the password it holds.

**Travel key.** `tskey` and `hub` go through the same check and save as the setup page, into the existing sealed slot, and the
client erases the key after the join as designed.

**Reset.** Reset (swipe up on the face for Quick settings, the Reset button in the bottom row, then hold 3 s on the confirm screen) clears every namespace except the head and radio calibrations:
the record, K, the face, the route and the first-run answers all go, and the robot opens its hotspot again.

**Not in this record, and why (patch SF143).** Voice speed and pitch: the robot has no such setting (the voice is made by the host; the robot plays audio). The face recipe asset: it is a signed asset in the asset store (format `maipai_assets_core.h`, kind 2, owner-trust checked on install), so an offline store image would need the signing step inside the installer. The host installs it over the paired link with the existing asset install, right after the first connection; that needs no firmware change. If an offline store image is wanted anyway, it is a separate piece of work (size M) and the record stays as is.

**Numbers (nofont build, measured):** SF141 and SF142 together +4,800 bytes of app (0x3c7800 in all, 23% of the app slot free);
no RAM after boot (the record is read into one 600 byte structure that is erased and freed at the end of boot).

## What the robot sends to the host (for the host's approval and its tests)

Read from the firmware (`websocket_protocol.cc`, `system_info.cc`, `board.cc`), not from memory.

**The connection.** The robot opens a WebSocket to `websocket/url` (the typed form `ws://host:port`; with the encrypted link on it uses the encrypted listener instead). Headers on the upgrade request, exactly:

| Header | Value | Source |
|---|---|---|
| `Authorization` | `Bearer <token>`; the word `Bearer ` is added unless the saved token already contains a space; the header is left out when no token is saved | NVS `websocket/token` (the record's `token`, or the one the host sent in a `maipai_token` message) |
| `Protocol-Version` | decimal, 1 unless NVS `websocket/version` says otherwise | the saved setting |
| `Device-Id` | the Wi-Fi station MAC, lowercase hex pairs separated by colons, 17 characters, for example `aa:bb:cc:dd:ee:ff` | `esp_read_mac(ESP_MAC_WIFI_STA)`; the installer can read the same MAC over USB when it flashes; it never changes |
| `Client-Id` | a random UUID version 4, lowercase, 36 characters with dashes | made on the first boot after a flash or a Reset and saved in NVS `board/uuid`; it is NOT known before the first boot and a Reset gives a new one, so the host must approve a robot by `Device-Id`, never by `Client-Id` |

**The order.** (1) The upgrade request with those headers. (2) The robot sends its own text frame `{"type":"hello", ...}` at once (version, features, transport, audio parameters; the feature word `link_proof: true` is present when the robot holds the pairing key K). (3) It waits up to 10 seconds for the host's `{"type":"hello", ...}`. A host that has not approved the robot accepts the socket and closes it before its hello (close code 1008): the robot logs "Failed to receive server hello (the hub closed the connection first)", retries with backoff, and after two in a row shows "waiting for approval". (4) After taking the host's hello, a robot that holds K sends the link proof frame (docs/design/link-proof.md) with `device_id` in the same colon form as `Device-Id`. The proof therefore never reaches a host that closes before its hello: the host must decide from the headers alone, so for a pre-paired robot the installer registers the `Device-Id` as approved and the issued token as valid at the moment it writes the record.

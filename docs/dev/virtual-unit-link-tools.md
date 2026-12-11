# Virtual unit: pairing, sealed key and time source

The virtual unit answers the link and time tools of the firmware track, so host tests and the end to end scenarios exercise them before a unit is flashed. Nothing here has run on a unit: the answers follow the firmware track's written shapes (patches SF128, SF131, SF132, SF133, SF135), not measured behavior.

## What it answers

| Tool or event | What the virtual unit does |
|---|---|
| `link_paired` | Pushed event, read with `sim.link.events` (drains the list): `{paired:false}` after forget. The digit pairing exchange is gone (patch SF148): a robot is adopted by cable with its key in flash, and `sim.link.setup {key_hex}` gives the stand-in that key. |
| `self.tailnet.status` | Adds `sealed_key`, `paired`, `link_encrypted` and `pairing:{waiting, expires_s}` to the earlier fields. |
| `self.link.forget`, `self.link.set_encrypted` | Forget erases K (refused when locked). Encrypted needs a pairing key. |
| `self.tailnet.seal_challenge`, `self.tailnet.set_sealed` | The unit side of wire shape v1, written with `hashlib` and `hmac` only: one HKDF of 64 bytes, a tag over peer, enabled and now, a 120 s single-use challenge (the same challenge while one is live), five bad seals lock it out for 300 s. Errors: `not_paired`, `locked`, `locked_out`, `no_challenge`, `expired`, `bad_seal`, `bad_key`, `bad_address`, `not_compiled`. The known-answer vector of `scripts/seal-vector.py` opens. |
| Join | After a sealed key with `now`, the unit is `connecting`, then `up` after 3 s when the key carries the `FAKETESTKEY0000` mark, otherwise `failed`. `sim.tailnet.setup {compiled}` turns the client on (off by default, as before). |
| `self.time.set_source`, `get_source`, `status` | Source `host` or an address; the words `source_empty`, `source_too_long`, `source_bad_character`, `source_not_an_address`, `source_not_saved`; status errors `none`, `network_down`, `no_reply`, `stale` (older than a day). The host's `self.clock.set` is the sync for source host. `self.version.get` carries `features.time_source`, and `link_proof` once the unit holds K. |
| Game names | `self.game.list` uses the new ids (`schema/game-names.json`); a call by an old id (for example for scores) acts as the new id and is never shown. |

## The proof frame

`StackChanFirmware` (the simulated unit in `host/tests/stackchan_sim/firmware.py`) takes `proof_mode`: `good`, `missing` (holds K, announces and sends nothing) or `replay` (sends the frame recorded on an earlier connection). It records `proof_rejected` frames in `rejected_reasons` and then waits `reject_wait_s` (300 s on the real unit) before it connects again.

## Where it lives

- Tools: `scripts/virtual-unit/tools/link.py`. Tools the firmware has built but `schema/tools.json` does not list yet sit in `scripts/virtual-unit/tools-pending.json`; delete an entry when the schema lists it (a test fails while both hold it).
- Tests: `host/tests/test_vu_tools_link.py` (25 checks). End to end: `e2e_link.py` with `link_seal_join link_proof_modes time_source`, run with `host/.venv/bin/python scripts/virtual-unit/e2e.py link_pair ...`.

## Not covered

The key exchange itself (`key_exchange` in `e2e_extra.py` runs the unit's real key schedule), the encrypted listener, the pixels of the pairing banner, the web page's Pair button (app track) and SNTP on a real unit. The tools-pending shapes for `self.time.*` come from the firmware notes because the patch is not on any pushed branch yet: check them against SF135 when it is.

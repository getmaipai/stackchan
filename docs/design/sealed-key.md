# The sealed tailnet key

Placement: unit firmware (patch SF128) and host (app track). The wire shape is exact: the host half is built against it, and `scripts/seal-vector.py` is the reference that makes the same bytes as the unit's C test.

The private-network key (a Tailscale auth key, `tskey-...`, about 70 characters) is long to type on the robot's own setup page, and the plain link to the host is not encrypted. So the paired host seals the key with the pairing key and sends the sealed form. The key never crosses the link in clear, and only a host that holds the pairing key can make a seal the unit accepts.

## Steps

1. The host calls `self.tailnet.seal_challenge` and gets a single-use 16 byte challenge (base64, valid 120 seconds). A unit without a pairing key answers `not_paired`.
2. The host builds the seal. Let K be the 32 byte link key from pairing. `okm = HKDF-SHA256(K, salt = challenge, info = "maipai tailnet key seal v1", 64)` (one derivation of 64 bytes); `enc = okm[0:32]` and `mac = okm[32:64]`. The key text is `pt` (starts `tskey-`, 20 to 160 bytes, length `n`). Keystream block `i` is `HMAC-SHA256(enc, be32(i))`; `ct = pt XOR keystream[0:n]`; `tag = HMAC-SHA256(mac, "v1" || challenge || be16(n) || ct || aux)[0:16]` with `aux = be16(len(peer)) || peer || enabled || now` (`enabled` and `now` are one byte each, 0 or 1; `peer` at most 15 characters, empty when none is sent). The settings that travel with the key are inside the tag, so nobody on the link can change the hub address or the switches: send `peer`, `enabled` and `now` to `set_sealed` exactly as sealed. The message is `0x01 || n || ct || tag`, sent as base64.
3. The host calls `self.tailnet.set_sealed` with `sealed` (and `peer`, `enabled`, `now` as in `self.tailnet.set`).

## Rules on the unit

- Each challenge is used once: every `set_sealed` attempt uses it up, a good one or not. Asking for a challenge while one is still live returns the same one. After 5 bad seals in a row the tools answer `locked_out` for 5 minutes, then work again (a good seal clears the count).
- The tag is checked in constant time before anything is decrypted. The opened text must start `tskey-`.
- The key is saved the way the setup page saves it, erased once the unit has joined, never logged and never echoed. Every buffer is wiped.
- Both tools are user-only (the vendor path cannot call them) and a locked unit refuses them.

## Pairing and the encrypted link

The pairing key is the same key that the encrypted link (TLS with a pre-shared key) uses. Holding it no longer makes the unit connect only over TLS: the encrypted link is its own setting (`self.link.set_encrypted`, off by default), so pairing the host to send the key leaves the link as it was.

# The link proof (pairing trust B)

Placement: unit firmware (patch SF130) and host (app track). The wire shape is exact; `scripts/link-proof-vector.py` is the reference and the unit's C test holds the same bytes.

A unit that was paired (it holds the link key K, see `link-key-exchange.md`) proves it, once per connection, in the first frame it sends on the plain link, so the host does not have to trust a Device-Id and Client-Id that anyone could copy.

1. The host sends a fresh random `session_id` (16 to 64 characters, only letters, digits, `-`, `_` and `.`: the unit puts it into a JSON string as it is and sends no proof for any other id) in its hello answer, on every connection.
2. Right after taking that hello, a paired unit sends `{"type":"proof","session_id":"<the id>","device_id":"<lowercase MAC>","mac":"<base64 of 16 bytes>"}`. An unpaired unit sends nothing.
3. `kp = HKDF-SHA256(ikm = K, salt = empty, info = "maipai-stackchan-link-proof-v1" || 0x00 || device_id, 32)` and `mac = HMAC-SHA256(kp, "mp-link-proof-v1" || 0x00 || device_id || 0x00 || session_id)[0:16]`.
   The `mac` field on the wire is the standard base64 (with padding, 24 characters) of the 16 bytes. `scripts/link-proof-vector.py` prints the hex form for reading and the base64 form that goes in the frame.
4. The host checks the mac in constant time against its own K for that device id and the session id it issued on this connection. What it does with a missing or wrong proof follows its policy for the unit.

A recorded proof is useless on another connection. An attacker who relays the live connection both ways can still relay the proof: only the encrypted link closes that. This proves possession of the key; it does not encrypt.

The proof goes one way: the unit does not check the host, so a fake host on the plain link can collect a valid proof for a session id it chose and pass it on to the real host while it is also connected. Only the encrypted link (`self.link.set_encrypted`) closes that.

## What the unit announces and what it does without an answer

- The unit's hello carries the feature word `link_proof: true` in `features` when it holds the pairing key (it will send a proof on this connection). An unpaired unit leaves the word out and sends no proof.
- The proof is one frame, sent once, right after the hello is taken. The unit does not wait for an answer, does not retry and does not close the link when the host says nothing: if the host rejects the proof it closes the connection itself, as its policy says. A unit that gets no answer behaves exactly as it did before the proof existed.

## When the host rejects the proof

The unit cannot read the close code or reason of a closed socket (its socket layer does not pass them on). So a host that rejects a proof sends one text frame `{"type":"proof_rejected","reason":"..."}` just before it closes the connection (close code 1008). The unit then shows "The host did not accept this robot's pairing. Pair it again from the web app." and waits 5 minutes before it connects again, so it does not send a proof that cannot pass every few seconds. A restart clears the wait. `self.version.get` carries `features.link_proof: true` for a unit that holds the key, the same word as the hello. The unit sends its proof within 100 ms of taking the host's hello (well inside a 2 second limit).

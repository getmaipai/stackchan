# Virtual unit bridge (lab only)

The bridge adds one simulated StackChan to the running host voice link. It is available only when `MAIPAI_DEV_VIRTUAL=1` and a local administrator opens the settings host. It uses the host's configured model key, speech services, STT and TTS. The browser sends 16 kHz mono signed 16-bit PCM to this computer over HTTP; the server returns decoded reply PCM and cues through SSE.

This is a stopgap for exercising real host turns from the 3D playground. It does not prove the physical microphone, wake detector, echo path, touch zones, Wi-Fi, robot timing or memory margins.

## Endpoints

All paths are under `/api/stackchan/dev/virtual/unit/`. POST requests use `application/json` and return JSON.

| Method and path | Request | Success |
|---|---|---|
| `POST start` | `{ "device_id": "00:00:00:5a:5a:01" }`, optional | `{ "running": true, "device_id": "...", "connected": false }`; poll status until connected |
| `POST stop` | `{}` | `{ "running": false, "connected": false }`; disconnects and removes the virtual pairing |
| `POST wake` | `{ "text": "Hi, Stack Chan" }`, optional | `{ "ok": true }`; sends the host's wake detect event |
| `POST uplink` | `{ "pcm_b64": "...", "final": false }` | `{ "ok": true }`; PCM is signed 16-bit little-endian, mono, 16 kHz, max 64 KB decoded per call. `final: true` flushes the utterance and sends listen stop |
| `GET status` | none | `{ "running": true, "device_id": "...", "connected": true }` |
| `GET events` | none | `text/event-stream`; each `data:` line is one JSON event, with a comment heartbeat every 15 seconds |

The default device id is reserved for this throwaway unit. The bridge only removes that id when starting or stopping. Do not choose a physical robot's Device-Id.

Event types:
- `state`: `state` is `idle`, `listening`, `thinking` or `speaking`.
- `wake`: `text`, sent when a wake is posted.
- `expression`: the host's expression cue. The mood is in the field `emotion` (not `name`), for example `neutral`, `happy`, `sleepy`, `thinking`, `surprised`; other host cue fields come along, and a system cue arrives as `cue` plus `data`.
- `caption`: `text`, the exact words of the sentence about to play. A caption of one zero-width space (U+200B) is the host's signal to clear the line; ignore it as text.
- `tts_audio`: `pcm_b64` (base64 16-bit mono PCM) and `rate` (Hz). `tts_stop` marks the end of a reply.
- `turn_done`: `ms`, the time from the wake (or from the end of a follow-up utterance) to the end of the first reply stream.
- `privacy`, `volume`: the matching host tool calls. `listen`: a host listen request (the follow-up window).
- `error`: a plain `message`.
`GET status` is not needed by the page; start returns the same fields.

## Example

```sh
curl -s -X POST http://127.0.0.1:9782/api/stackchan/dev/virtual/unit/start -H 'Content-Type: application/json' -d '{}'
curl -s -X POST http://127.0.0.1:9782/api/stackchan/dev/virtual/unit/wake -H 'Content-Type: application/json' -d '{}'
curl -N http://127.0.0.1:9782/api/stackchan/dev/virtual/unit/events
```

The lab switch must be enabled before the host starts. Keep the settings server on loopback and stop the virtual unit when the playground session ends.

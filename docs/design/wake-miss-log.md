# Wake miss log

When WakeNet does not accept speech, the host can show what the microphone front end saw. WM01 records idle speech lasting at least 300 ms and one microphone level mark per minute. Each record includes the peak level, time since the last accepted wake and whether echo cancellation is on.

The unit sends `wake_miss` device events. The host writes speech as `unit wake missed?` and the periodic level as `unit mic mark`. These events are diagnostics and do not trigger touch behavior. WakeNet does not expose rejected-candidate scores or thresholds, so the record describes speech and signal level rather than a recognition score.

On the devgap image, WM02 also sends `aec_trace` once a second while the AFE receives frames. Its microphone and reference RMS values show the two fed input slots, the output RMS describes fetched AFE audio, and `feed_drops` counts ESP-SR feed calls that wrote fewer bytes than requested. These measurements show the reference level and ring pressure without changing echo cancellation.

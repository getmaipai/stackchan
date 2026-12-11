# StackChan home pose (2026-12-01)

Where the head rests when nothing asks it to look elsewhere. Code: `host/maipai_body/bodies/stackchan/home_pose.py`.

- **Speaker home.** When the head turns to face someone who spoke (a fresh face, or a person box), that bearing becomes home for 10 minutes (`SPEAKER_TTL_S`). The yaw is clamped to 40 degrees.
- **Default home.** With no recent speaker: straight ahead, tilted 10 degrees up from level (`DEFAULT_PITCH_DEG`; 4 degrees was too small to see on the unit). It reads as ready to listen, not staring at the floor.
- **Where it applies.** The settle after every turn, and the return after a spoken look command ("look left", then back). An explicit "look straight" still goes to dead center.
- **Unchanged.** Glances, face following and idle wandering move the head as before, then come back to home. The head gate still decides whether a move happens.
- **Numbers are unmeasured.** Tune `DEFAULT_PITCH_DEG` and the 10 minute memory after watching the unit.

Tests: `host/tests/test_home_pose.py`.

The first settle after the host starts always goes to home, even when no move had left center, so a robot left level at boot lifts to the home tilt. The person search also returns home when it gives up or loses a follow.

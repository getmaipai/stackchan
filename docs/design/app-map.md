# app.py map (generated, do not edit)

Classes and functions of `host/maipai_body/app.py` (5742 lines) with line spans. Regenerate: `python3 scripts/make-app-map.py`.

## class `_AppRunner` (lines 83-95): The small runner the host program starts: it builds the app, runs it and stops it.
- def `__init__` (88-89)
- def `wrapped_run` (91-92)
- def `stop` (94-95)

## class `StackChanBehavior` (lines 144-2351): Shared expression and bounded anonymous tracking for an attached StackChan.
- def `__init__` (147-416)
- def `presence_thread_alive` (419-420)
- def `_with_lease` (422-434)
- def `hold_pose` (436-438): Keep the post-turn settle from undoing a head pose the person just asked for.
- def `render_primitive` (440-453)
- def `_unit_firmware_version` (455-459): The firmware version the unit reported, or None before its first report.
- def `note_listen_start` (461-464): Called at once, on the turn's own thread, when a listen opens: the face and phase events reach this
- def `_is_listening` (466-471)
- def `render_turn_state` (473-594)
- def `start_presence` (596-611)
- def `_presence_loop` (613-673)
- def `post_scene` (675-717): Send Home one camera picture now and then so it can describe the room (never in a turn).
- def `_post_scene_now` (719-729)
- def `vision_ask` (731-771): Post a picture for a question about what it sees; True when Home described it.
- def `search_tick` (780-942): Drive a look around, or start one when the picture calls for it (presence loop).
- def `_look_ready` (948-950)
- def `_tracker_ready` (952-961): The tracker can run: the Look model is loaded (bodies and faces), or at least the face
- def `_tracker_tick` (963-999): Feed the tracker the newest look and perform what it asks. True when it has the head
- def `_tracker_start` (1001-1005): Begin an attempt on a person someone else already found (the speaker turn, the sweep).
- def `_tracker_apply` (1007-1052)
- def `_log_tracker` (1054-1060)
- def `_false_person_tick` (1062-1083): Count looks with a person box while no face is seen; one line per window without a
- def `find_person` (1088-1100): The person asked the robot to turn to them ("turn to me", "find me", "I'm down here").
- def `search_after_set_down` (1102-1114): MOVE-SCENE-05: the unit was handled and is down. Start the 0.2.59 look for a face once
- def `_react_at_once` (1118-1141): Move now, before any frame can be seen (the camera is paused while the unit listens
- def `face_yaw` (1143-1153): Yaw in degrees (left negative) toward the face seen a moment ago, or None.
- def `_point_at_face` (1155-1178)
- def `_start_asked_search` (1180-1196)
- def `_tell_not_found` (1198-1207)
- def `_note_room` (1209-1232): Learn the empty room while nobody seems to be there; measure how the newest picture
- def `_note_own_move` (1234-1236): The head is being moved by the robot itself: the picture will move for a moment.
- def `head_moved_ago` (1238-1244): Seconds since the robot last moved its own head (None if it has not).
- def `_real_motion_age` (1246-1258): Seconds since something other than the robot's own head move stirred the picture.
- def `_still_look_due` (1260-1274): May a look started only by the picture differing from the room run now? Not inside
- def `_wake_look_local_block` (1278-1299): Why the head must not look around now, from what the host itself knows ("" when free). No camera fra
- def `_wake_look_allowed` (1301-1321): Every gate for the look on the wake word, then the once-per-15-s allowance (taken here). The caller 
- def `_start_wake_look` (1323-1331): After the glance up: the pan runs in its own thread so the turn is never held up.
- def `stop_wake_look` (1333-1338): End the pan at once (a touch, the reply, the turn's end); the head stays where it is and the settle 
- def `_wake_look_run` (1340-1375)
- def `hand_holding` (1379-1381): True while an open palm keeps the head still.
- def `hand_eligible` (1383-1398): Whether a camera frame may go to Home for hand reading: awake, no turn, camera on, and a person in v
- def `hand_wave` (1400-1410): A wave: greet back with the happy face for a moment, and a nod when the head may move. Never a spoke
- def `hand_hold_still` (1412-1421): An open palm: stop looking about and keep the head still for a while.
- def `shared_look_block` (1425-1429): Why the head must not glance where a person looks ("" when free).
- def `stare_wake_block` (1431-1441): Why a held look must not open the microphone now ("" when free).
- def `room_survey_block` (1443-1455): Why the robot may not look around the room for Home now ("" when free).
- def `room_survey_move` (1457-1462): One slow head turn of the room survey, through the head gate. Raises when the head may not move.
- def `room_survey_grab` (1464-1468): One fresh camera picture for the survey, or None. The frame is not kept.
- def `home_cue_turn` (1470-1486): One small head move for a cue Home raised in a turn, through the head gate and the lease. True when 
- def `shared_look_pose` (1488-1491): Where the head points now, (yaw, pitch up) in degrees, as the person tracker remembers it.
- def `shared_look_turn` (1493-1510): One smooth head turn for the shared look, through the head gate and the lease. True when the head mo
- def `shared_look_picture` (1512-1521): Send Home one picture of where the person was looking, tagged with the direction. The frame is not k
- def `_glance_up_for_speaker` (1523-1545): Someone spoke and no face is in view: a brisk, smooth glance up now (the camera is
- def `_search_pose` (1547-1559)
- def `_move_head_slowly` (1561-1581): One eased move at the servo's slowest setting; inside a turn the turn holds the lease.
- def `_end_search` (1583-1637)
- def `dark_confirmed` (1639-1642)
- def `light_now` (1644-1659): The light bucket the robot stands behind: a "dark" from a picture with no detail waits
- def `light_for_sight` (1661-1668): The bucket for a spoken light question, from the newest picture (up to a minute old).
- def `watch_for_faces` (1670-1758): Look for a face in the unit's latest camera frame about twice a second.
- def `_person_hint` (1760-1762): The detector's best person score on the newest look (below the box threshold).
- def `_note_sees` (1764-1792): What the camera sees now, for the ring: a face, a person box, a possible person (a
- def `face_age` (1794-1796): Seconds since a face was last seen, or None if none has been.
- def `_rest_at_home` (1798-1811): After the neutral settle, ease the head to the home pose when that is not straight ahead.
- def `_turn_toward_face` (1813-1834): On listen start, turn toward the face seen a moment ago and hold the turn through the
- def `_turn_toward_person` (1836-1867): No fresh face at listen start, but the Look detector saw a body a moment ago: one brisk
- def `_may_follow` (1869-1877)
- def `greet` (1879-1895): A gesture greeting: a happy face for a moment, and a nod when the head may move.
- def `greeted_at` (1897-1899): Monotonic seconds when the last greeting face was shown, or None if there was none.
- def `reaction_blocked` (1901-1903): True while the robot is thinking or speaking: a touch reaction is not shown then.
- def `fallen_reason` (1905-1921): Why the unit lies or hangs wrong (fallen, upside down, on its side, not upright), else "".
- def `_motion_hold_reason` (1923-1937): Why no move may be asked now (held or carried, or the battery hold), else "". The unit refuses such 
- def `show_face` (1939-1958): Show a face for a moment; the face watchdog puts the idle face back.
- def `wake_on_touch` (1960-2204): Read the unit's touch, swipe and shake events; wake a sleeper, tell the reactions.
- def `extra_unit_tick` (2206-2221): One pass for a unit after the first (docs/plan/per-unit-behavior.md): touch, reactions, orientation,
- def `_note_unit_aec` (2223-2227): The unit's own echo canceller is running (its trace or wake report says so).
- def `_warn_limited` (2229-2235): One warning with its traceback per minute per cause: a loop that fails five times a
- def `face_watchdog` (2237-2268): Never leave the face stuck (eyes shut, mouth open) after a lost frame or an odd exit.
- def `unit_connected` (2270-2272): The unit (re)connected: it boots awake, so the rest clock must not count its time off.
- def `body_asleep` (2274-2276): True while the rest policy has the head down (drowsy or asleep). Speech waits on this (announce.py, 
- def `say_awake` (2278-2289): The one gate for speech that is not a turn (timers, sounds): wake first, confirm, then speak; never 
- def `speech_tucked` (2291-2293): True while carried, held or fallen (the unit's own detection): speech must not wake or move the head
- def `wake_for_speech` (2295-2297): Something needs the robot to speak: count it as a person's activity, so the rest policy wakes it and
- def `rest_step` (2299-2322): One pass of the rest policy: drop the head and sleepy face after a long quiet spell.
- def `_rest_head_held` (2324-2328): True while the rest head pose must wait: at listen start of a wake from rest, and during listening.
- def `stop_presence` (2330-2339)
- def `close` (2341-2351)

## class `StackChanBody` (lines 3858-3872): What the StackChan body is made of before its services start: the two servers, the pairing and link 

## class `LinkStack` (lines 4777-4784): The hub link and the offline ladder over it, built together.

## class `_UpdateBuilds` (lines 5252-5268): The highest update build number this host has accepted, kept in a small file (anti-rollback on the h
- def `__init__` (5255-5256)
- def `highest` (5258-5263)
- def `record` (5265-5268)

## class `_UnitAlarms` (lines 5613-5642): Voice alarms and timers for several units: each unit's own AlarmControl over that unit's own timer s
- def `__init__` (5617-5619)
- def `_for` (5621-5632)
- def `parse` (5634-5636)
- def `run` (5638-5642)

## class `MaiPaiBody` (lines 5650-5717): The MaiPai body: the hub link and this robot's service.
- def `__init__` (5653-5684)
- def `run` (5686-5717): Run the body: install the SIGINT handler, start the hub link

## module functions

- def `_reaction_kind` (105-112): What the reactions hear: a head touch the unit confirmed with its motion sensor (firmware
- def `_stackchan_selected` (115-119): Whether this Bot process is configured to serve a StackChan body.
- def `_no_hub_discovery` (122-124): An explicit Home URL is the configured trust anchor for sidecars.
- def `_start_stackchan_night` (2354-2482): BOT-FACE-NIGHT-01: the face color and night rule on a StackChan.
- def `_turn_active` (2485-2487)
- def `_unit_not_upright` (2490-2495)
- def `_unit_muted` (2498-2500): The unit's hard mute; False before the privacy state is wired (and in tests).
- def `_wire_power` (2503-2529): The host's idle-motion rule (power_idle.py): follows night and the configured level, re-asserts afte
- def `_wire_light_and_health` (2532-2632): The ring light service, the e-stop recovery loop, the camera cue, and the unit-event routing (self-h
- def `_wire_hub_services` (2635-3161): The hub-facing StackChan services: head, brightness and volume commands, timers and announcements, t
- def `_wire_shortcuts` (3164-3175): The Shortcuts page (firmware patch SC01): a press on the first unit and on every other unit reaches 
- def `_note_away` (3178-3182): A `ws_away_notice {away_s}` event from a unit: it showed its banner after the host was out of reach 
- def `_wire_privacy` (3185-3274): Mute, vision off and full quiet (firmware 105 to 108, docs/dev/history/stackchan-mute-2026-11-13.md)
- def `_wire_timers_and_announcements` (3277-3462): On-unit timers and hub announcements: the hub commands that drive them.
- def `_wire_sounds` (3465-3506): The unit's own sounds from the host side (firmware patches 115 to 118, sounds.py).
- def `_face_service` (3509-3519): One FaceService for this host: the unit's face tools through the live voice link.
- def `_unit_extras` (3522-3537): One UnitExtras for this host: word reactions, clock and zone, network test and unit
- def `_device_tool_reply` (3540-3552): One unit tool call for the settings page. A unit that is not connected or did not answer is
- def `_unit_plays_thinking_tone` (3555-3561): True when the unit's own thinking tone is on and its firmware has it (so the host adds none).
- def `_local_synth` (3564-3571): The host's own local voice for rendering filler sounds, or None when no local speech server is set.
- def `_unit_call` (3574-3580): The unit tool call every settings-page service shares: a unit that is not connected counts as lost.
- def `_unit_remote` (3583-3611): The Remote page's actions. The camera button works only when the unit has the camera build: a unit t
- def `_picture_service` (3614-3623): One PictureService for this host: the owner's picture faces, sent through the live voice link.
- def `_turn_sink` (3626-3683): One turn event: move the face and set the ring's funnel state (the light standard).
- async def `_start_encrypted_listeners` (3686-3722): Open the encrypted ports next to the plain ones, on every interface (LAN and tailnet alike).
- def `_wire_firmware_update` (3725-3853): The signed-update path from Home to the unit: ask, download, verify (key and build number), serve on
- def `_build_stackchan_body` (3875-4019)
- async def `_serve_stackchan_channels` (4022-4156)
- def `_start_discovery_advert` (4159-4168): The mDNS advertisement of the voice server on the home network (discovery_advert.py); None when ``[d
- def `_wire_look_owner` (4174-4213): Who turns toward faces (look_owner.py): the heartbeat that holds the unit's owner lease while the Ho
- def `_wire_brain_page` (4216-4256): The Brain page and the first-run page (brain_setup): three ways to get a brain; starts the local mod
- def `_quiet_registry_values` (4259-4279): A unit's saved quiet schedule and "Quiet now" as the registry keys the sound service and the night r
- def `_wire_idle_setting` (4282-4374): The page's "Idle movement" (off, calm, lively; default off) sets the one idle level every
- def `_wire_installed_sets` (4377-4410): The 'On my robot' page: per-robot installed sets, the first-run defaults, and a retry loop for a rob
- def `_wire_assets` (4418-4436): Signed, ranged, cacheable delivery of the packs a unit is meant to hold (assets.py): a unit gets onl
- def `_start_settings_page` (4442-4652): Serve the core settings page from the live host (loopback, port 8051; 0 turns it off).
- def `_run_stackchan_service` (4657-4683)
- def `_app_version` (4692-4699): The installed `maipai-bot` version, or None when the package is not
- def `_data_dir` (4702-4704)
- def `_default_pairing_path` (4707-4708)
- def `_default_models_cache_dir` (4711-4712)
- def `_warm_stop_words_at_start` (4715-4728): Load and warm the one stop-word spotter in the background so no reply pays for it.
- def `_sigint_handler` (4744-4751): Return a handler that turns SIGINT into a normal stop_event.set().
- def `_sleep_after_s` (4759-4773): LINK-STATE-01's "after N minutes" setting, from the environment (no
- def `_build_link_stack` (4787-4836): LINK-STATE-01's wiring. Rung 1's recognizer and router are left
- def `_link_state_payload` (4841-4854): The settings page's frame: pairing as before, plus the ladder's phase
- def `_host_values` (4873-4890): The robot.* values the host reads: what the dashboard saved (speech delivery, rest times, battery wa
- def `_detector_ready` (4919-4922): True once the face model is loaded, so "I see nobody" is a real answer.
- def `_wire_orientation` (4925-4991): Pose faces, lines, screen rotation and the motion hold for the unit's orientation events.
- def `_remote_forced_off` (4994-4997)
- def `_configured_hub_url` (5000-5010): The hub address: MAIPAI_HUB_URL, else `[home] url` in robot.toml (StackChan only).
- def `_start_wake_word_maker` (5013-5029): The wake word maker's routes, only when it is switched on (nothing is imported otherwise).
- def `_start_interpreter` (5032-5046): The interpreter's dashboard page, only when it is switched on (nothing is imported otherwise). The b
- def `_pantry_window` (5049-5055): The refill window: the owner's quiet hours when they are set, else 02:00 to 05:00 (decision 35).
- def `_leave_stock_units` (5058-5067): The person left the stock route on the Brain page: each connected unit that has the tool erases its 
- def `_start_language_coach` (5070-5110): The language coach's pages and routes, only when it is switched on (nothing is imported otherwise). 
- def `_start_pantry` (5113-5171): The content pantry's routes and its model, only when it is switched on (nothing is imported otherwis
- def `_start_coding_companion` (5174-5206): The coding companion's endpoint, only when it is switched on (nothing is imported or opened otherwis
- def `_lan_address` (5209-5220): This computer's address on the local network (the one a phone on the same Wi-Fi can reach).
- def `_update_check` (5223-5249): The image check of the host's update path. A 120-byte package carries a build number that has to be 
- def `_note_child` (5271-5280): Home says a child is (or is no longer) near a unit: the command bus limits the model's sounds.
- def `_no_hub_configured` (5283-5299): No Home to talk to: no hub URL is set and the owner did not choose brain "home".
- def `_on_cable` (5302-5311): Home reads the check-in's ``charging`` as "plugged in": a full battery that rests on its cable still
- def `_start_robot_checkin` (5314-5524): Report the connected StackChan to the hub: address, firmware, memory, boot reason.
- def `_hub_credentials_reader` (5527-5545): Build a live credentials reader that retains the last good URL.
- def `_load_yunet_model` (5548-5552): The verified YuNet file: from the local model cache, else synced from the paired hub.
- def `_load_pinned_model` (5555-5571): A verified pinned model file: from the local cache, else synced from the paired hub.
- def `_effective_idle_level` (5574-5576): The idle level acted on: Home's default "calm" counts as "still".
- def `_command_credentials` (5579-5591): The command channel's reader: ``(base_url, session_cookie)``, in that order.
- def `_clock_synced` (5596-5599): ROBOT-TIME-01: false until the first contact with the hub since boot.
- def `_alarm_control` (5604-5610): Voice alarms and timers, run through the unit's own timers (None when the timer service is off).
- def `_clock_setter` (5645-5647): A hosted body (StackChan) never sets its host computer's clock and never runs sudo.

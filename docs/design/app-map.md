# app.py map (generated, do not edit)

Classes and functions of `host/maipai_body/app.py` (6469 lines) with line spans. Regenerate: `python3 scripts/make-app-map.py`.

## class `StackChanBehavior` (lines 232-2415): Shared expression and bounded anonymous tracking for an attached StackChan.
- def `__init__` (235-505)
- def `presence_thread_alive` (508-509)
- def `_with_lease` (511-523)
- def `hold_pose` (525-527): Keep the post-turn settle from undoing a head pose the person just asked for.
- def `render_primitive` (529-542)
- def `_unit_firmware_version` (544-548): The firmware version the unit reported, or None before its first report.
- def `note_listen_start` (550-553): Called at once, on the turn's own thread, when a listen opens: the face and phase events reach this
- def `_is_listening` (555-560)
- def `render_turn_state` (562-683)
- def `start_presence` (685-700)
- def `_presence_loop` (702-762)
- def `post_scene` (764-806): Send Home one camera picture now and then so it can describe the room (never in a turn).
- def `_post_scene_now` (808-818)
- def `vision_ask` (820-860): Post a picture for a question about what it sees; True when Home described it.
- def `search_tick` (869-1031): Drive a look around, or start one when the picture calls for it (presence loop).
- def `_look_ready` (1037-1039)
- def `_tracker_ready` (1041-1050): The tracker can run: the Look model is loaded (bodies and faces), or at least the face
- def `_tracker_tick` (1052-1088): Feed the tracker the newest look and perform what it asks. True when it has the head
- def `_tracker_start` (1090-1094): Begin an attempt on a person someone else already found (the speaker turn, the sweep).
- def `_tracker_apply` (1096-1141)
- def `_log_tracker` (1143-1149)
- def `_false_person_tick` (1151-1172): Count looks with a person box while no face is seen; one line per window without a
- def `find_person` (1177-1189): The person asked the robot to turn to them ("turn to me", "find me", "I'm down here").
- def `search_after_set_down` (1191-1203): MOVE-SCENE-05: the unit was handled and is down. Start the 0.2.59 look for a face once
- def `_react_at_once` (1207-1230): Move now, before any frame can be seen (the camera is paused while the unit listens
- def `face_yaw` (1232-1242): Yaw in degrees (left negative) toward the face seen a moment ago, or None.
- def `_point_at_face` (1244-1267)
- def `_start_asked_search` (1269-1285)
- def `_tell_not_found` (1287-1296)
- def `_note_room` (1298-1321): Learn the empty room while nobody seems to be there; measure how the newest picture
- def `_note_own_move` (1323-1325): The head is being moved by the robot itself: the picture will move for a moment.
- def `head_moved_ago` (1327-1333): Seconds since the robot last moved its own head (None if it has not).
- def `_real_motion_age` (1335-1347): Seconds since something other than the robot's own head move stirred the picture.
- def `_still_look_due` (1349-1363): May a look started only by the picture differing from the room run now? Not inside
- def `_wake_look_local_block` (1367-1388): Why the head must not look around now, from what the host itself knows ("" when free). No camera fra
- def `_wake_look_allowed` (1390-1410): Every gate for the look on the wake word, then the once-per-15-s allowance (taken here). The caller 
- def `_start_wake_look` (1412-1420): After the glance up: the pan runs in its own thread so the turn is never held up.
- def `stop_wake_look` (1422-1427): End the pan at once (a touch, the reply, the turn's end); the head stays where it is and the settle 
- def `_wake_look_run` (1429-1464)
- def `hand_holding` (1468-1470): True while an open palm keeps the head still.
- def `hand_eligible` (1472-1487): Whether a camera frame may go to Home for hand reading: awake, no turn, camera on, and a person in v
- def `hand_wave` (1489-1499): A wave: greet back with the happy face for a moment, and a nod when the head may move. Never a spoke
- def `hand_hold_still` (1501-1510): An open palm: stop looking about and keep the head still for a while.
- def `shared_look_block` (1514-1518): Why the head must not glance where a person looks ("" when free).
- def `stare_wake_block` (1520-1530): Why a held look must not open the microphone now ("" when free).
- def `room_survey_block` (1532-1544): Why the robot may not look around the room for Home now ("" when free).
- def `room_survey_move` (1546-1551): One slow head turn of the room survey, through the head gate. Raises when the head may not move.
- def `room_survey_grab` (1553-1557): One fresh camera picture for the survey, or None. The frame is not kept.
- def `home_cue_turn` (1559-1575): One small head move for a cue Home raised in a turn, through the head gate and the lease. True when 
- def `shared_look_pose` (1577-1580): Where the head points now, (yaw, pitch up) in degrees, as the person tracker remembers it.
- def `shared_look_turn` (1582-1599): One smooth head turn for the shared look, through the head gate and the lease. True when the head mo
- def `shared_look_picture` (1601-1610): Send Home one picture of where the person was looking, tagged with the direction. The frame is not k
- def `_glance_up_for_speaker` (1612-1634): Someone spoke and no face is in view: a brisk, smooth glance up now (the camera is
- def `_search_pose` (1636-1648)
- def `_move_head_slowly` (1650-1670): One eased move at the servo's slowest setting; inside a turn the turn holds the lease.
- def `_end_search` (1672-1726)
- def `dark_confirmed` (1728-1731)
- def `light_now` (1733-1748): The light bucket the robot stands behind: a "dark" from a picture with no detail waits
- def `light_for_sight` (1750-1757): The bucket for a spoken light question, from the newest picture (up to a minute old).
- def `watch_for_faces` (1759-1847): Look for a face in the unit's latest camera frame about twice a second.
- def `_person_hint` (1849-1851): The detector's best person score on the newest look (below the box threshold).
- def `_note_sees` (1853-1881): What the camera sees now, for the ring: a face, a person box, a possible person (a
- def `face_age` (1883-1885): Seconds since a face was last seen, or None if none has been.
- def `_rest_at_home` (1887-1900): After the neutral settle, ease the head to the home pose when that is not straight ahead.
- def `_turn_toward_face` (1902-1923): On listen start, turn toward the face seen a moment ago and hold the turn through the
- def `_turn_toward_person` (1925-1956): No fresh face at listen start, but the Look detector saw a body a moment ago: one brisk
- def `_may_follow` (1958-1966)
- def `greet` (1968-1984): A gesture greeting: a happy face for a moment, and a nod when the head may move.
- def `greeted_at` (1986-1988): Monotonic seconds when the last greeting face was shown, or None if there was none.
- def `reaction_blocked` (1990-1992): True while the robot is thinking or speaking: a touch reaction is not shown then.
- def `fallen_reason` (1994-2010): Why the unit lies or hangs wrong (fallen, upside down, on its side, not upright), else "".
- def `_motion_hold_reason` (2012-2026): Why no move may be asked now (held or carried, or the battery hold), else "". The unit refuses such 
- def `show_face` (2028-2047): Show a face for a moment; the face watchdog puts the idle face back.
- def `wake_on_touch` (2049-2293): Read the unit's touch, swipe and shake events; wake a sleeper, tell the reactions.
- def `extra_unit_tick` (2295-2310): One pass for a unit after the first (docs/plan/per-unit-behavior.md): touch, reactions, orientation,
- def `_note_unit_aec` (2312-2316): The unit's own echo canceller is running (its trace or wake report says so).
- def `_warn_limited` (2318-2324): One warning with its traceback per minute per cause: a loop that fails five times a
- def `face_watchdog` (2326-2357): Never leave the face stuck (eyes shut, mouth open) after a lost frame or an odd exit.
- def `unit_connected` (2359-2361): The unit (re)connected: it boots awake, so the rest clock must not count its time off.
- def `rest_step` (2363-2386): One pass of the rest policy: drop the head and sleepy face after a long quiet spell.
- def `_rest_head_held` (2388-2392): True while the rest head pose must wait: at listen start of a wake from rest, and during listening.
- def `stop_presence` (2394-2403)
- def `close` (2405-2415)

## class `StackChanBody` (lines 3920-3934): What the StackChan body is made of before its services start: the two servers, the pairing and link 

## class `LinkStack` (lines 4853-4860): The hub link and the offline ladder over it, built together.

## class `_SleepAuto` (lines 5318-5329): SLEEP-AUTO-01's pieces, so `apply_settings` can reach the live policy.
- def `apply_settings` (5325-5329)

## class `_AlarmSpeaker` (lines 5401-5424): The alarm's `AlarmPlayer`: a fixed chime and bundle clips through the
- def `__init__` (5405-5407)
- def `_speaker` (5409-5410)
- def `chime` (5412-5415)
- def `clips` (5417-5421)
- def `stop` (5423-5424)

## class `_UpdateBuilds` (lines 5803-5819): The highest update build number this host has accepted, kept in a small file (anti-rollback on the h
- def `__init__` (5806-5807)
- def `highest` (5809-5814)
- def `record` (5816-5819)

## class `_UnitAlarms` (lines 6321-6350): Voice alarms and timers for several units: each unit's own AlarmControl over that unit's own timer s
- def `__init__` (6325-6327)
- def `_for` (6329-6340)
- def `parse` (6342-6344)
- def `run` (6346-6350)

## class `MaiPaiBody` (lines 6358-6444): The MaiPai body, run by the daemon as its one app.
- def `__init__` (6363-6394)
- def `run` (6396-6444): Run the body: install the SIGINT handler, start the hub link

## module functions

- def `_reaction_kind` (193-200): What the reactions hear: a head touch the unit confirmed with its motion sensor (firmware
- def `_stackchan_selected` (203-207): Whether this Bot process is configured to serve a StackChan body.
- def `_no_hub_discovery` (210-212): An explicit Home URL is the configured trust anchor for sidecars.
- def `_start_stackchan_night` (2418-2546): BOT-FACE-NIGHT-01: the face color and night rule on a StackChan.
- def `_turn_active` (2549-2551)
- def `_unit_not_upright` (2554-2559)
- def `_unit_muted` (2562-2564): The unit's hard mute; False before the privacy state is wired (and in tests).
- def `_wire_power` (2567-2593): The host's idle-motion rule (power_idle.py): follows night and the configured level, re-asserts afte
- def `_wire_light_and_health` (2596-2696): The ring light service, the e-stop recovery loop, the camera cue, and the unit-event routing (self-h
- def `_wire_hub_services` (2699-3225): The hub-facing StackChan services: head, brightness and volume commands, timers and announcements, t
- def `_wire_shortcuts` (3228-3239): The Shortcuts page (firmware patch SC01): a press on the first unit and on every other unit reaches 
- def `_note_away` (3242-3246): A `ws_away_notice {away_s}` event from a unit: it showed its banner after the host was out of reach 
- def `_wire_privacy` (3249-3338): Mute, vision off and full quiet (firmware 105 to 108, docs/dev/history/stackchan-mute-2026-11-13.md)
- def `_wire_timers_and_announcements` (3341-3522): On-unit timers and hub announcements: the hub commands that drive them.
- def `_wire_sounds` (3525-3566): The unit's own sounds from the host side (firmware patches 115 to 118, sounds.py).
- def `_face_service` (3569-3579): One FaceService for this host: the unit's face tools through the live voice link.
- def `_unit_extras` (3582-3597): One UnitExtras for this host: word reactions, clock and zone, network test and unit
- def `_device_tool_reply` (3600-3613): One unit tool call for the settings page. A unit that is not connected or did not answer is
- def `_unit_plays_thinking_tone` (3616-3622): True when the unit's own thinking tone is on and its firmware has it (so the host adds none).
- def `_local_synth` (3625-3632): The host's own local voice for rendering filler sounds, or None when no local speech server is set.
- def `_unit_call` (3635-3641): The unit tool call every settings-page service shares: a unit that is not connected counts as lost.
- def `_unit_remote` (3644-3673): The Remote page's actions. The camera button works only when the unit has the camera build: a unit t
- def `_picture_service` (3676-3685): One PictureService for this host: the owner's picture faces, sent through the live voice link.
- def `_turn_sink` (3688-3745): One turn event: move the face and set the ring's funnel state (the light standard).
- async def `_start_encrypted_listeners` (3748-3784): Open the encrypted ports next to the plain ones, on every interface (LAN and tailnet alike).
- def `_wire_firmware_update` (3787-3915): The signed-update path from Home to the unit: ask, download, verify (key and build number), serve on
- def `_build_stackchan_body` (3937-4081)
- async def `_serve_stackchan_channels` (4084-4218)
- def `_start_discovery_advert` (4221-4230): The mDNS advertisement of the voice server on the home network (discovery_advert.py); None when ``[d
- def `_wire_look_owner` (4236-4275): Who turns toward faces (look_owner.py): the heartbeat that holds the unit's owner lease while the Ho
- def `_wire_brain_page` (4278-4318): The Brain page and the first-run page (brain_setup): three ways to get a brain; starts the local mod
- def `_quiet_registry_values` (4321-4341): A unit's saved quiet schedule and "Quiet now" as the registry keys the sound service and the night r
- def `_wire_idle_setting` (4344-4436): The page's "Idle movement" (off, calm, lively; default off) sets the one idle level every
- def `_wire_installed_sets` (4439-4472): The 'On my robot' page: per-robot installed sets, the first-run defaults, and a retry loop for a rob
- def `_wire_assets` (4480-4498): Signed, ranged, cacheable delivery of the packs a unit is meant to hold (assets.py): a unit gets onl
- def `_start_settings_page` (4504-4714): Serve the core settings page from the live host (loopback, port 8051; 0 turns it off).
- def `_react_hook` (4717-4721): The recorded-moves reaction hook of the Reachy body (MOVES-01); the StackChan host never loads the m
- def `_run_stackchan_service` (4724-4750)
- def `_app_version` (4766-4773): The installed `maipai-bot` version, or None when the package is not
- def `_data_dir` (4776-4778)
- def `_default_pairing_path` (4781-4782)
- def `_default_models_cache_dir` (4785-4786)
- def `_warm_stop_words_at_start` (4789-4802): Load and warm the one stop-word spotter in the background so no reply pays for it.
- def `_sigint_handler` (4818-4825): Return a handler that turns SIGINT into a normal stop_event.set().
- def `_log_state` (4828-4829)
- def `_sleep_after_s` (4835-4849): LINK-STATE-01's "after N minutes" setting, from the environment (no
- def `_build_link_stack` (4863-4912): LINK-STATE-01's wiring. Rung 1's recognizer and router are left
- def `_knock_hooks` (4915-4931): KNOCK-01's two hooks: the robot sleeps in the ladder's `sleeping` phase,
- def `_link_state_payload` (4934-4947): The settings page's frame: pairing as before, plus the ladder's phase
- def `_clip_speaker` (4950-4957): The offline clip speaker, or None while the bundle is not released
- def `_hold_neutral` (4960-4970): goto neutral, then hold - the floor `run_paired_body` starts
- def `_start_eyes` (4973-4983): The Reachy Eyes, or a null indicator when they cannot be started. An
- def `_attach_motor_safety` (4986-5018): SETTLE-GATE and MOTOR-RECOVER-01: every head command goes through the gate,
- def `_attach_eyes` (5021-5041): EYES-02: the one tap every mic open and frame read goes through, and the
- def `_host_values` (5050-5067): The robot.* values the host reads: what the dashboard saved (speech delivery, rest times, battery wa
- def `_eyes_settings` (5070-5074): The eyes' settings from the hub's settings frame; declared defaults before it.
- def `_eyes_presence` (5077-5079): Age-band presence is supplied by Home; unknown is the safe interim value.
- def `_build_conversation_loop` (5082-5284): Real construction, once paired: everything G9's `ConversationLoop`
- def `motor_reboot_handler` (5287-5302): The hub's `motor_reboot` (spec-v0.1.151): sent only after an adult said yes on the
- def `_build_attention` (5305-5314): S-EXPR-04: our own gaze and idle layers instead of the daemon's tracker.
- def `_build_sleep_auto` (5332-5346): SLEEP-AUTO-01: dark-and-quiet and quiet-hours sleep. Off unless
- def `_build_touch_detector` (5349-5356): TOUCH-01: an antenna push acknowledges, or wakes a sleeping robot. Off unless
- def `_build_offer_engine` (5359-5375): OFFER-01: the local spotter for the offer window, or None (offers are then
- def `_build_unmute_listener` (5378-5398): MUTE-LOCAL-01: the on-robot "listen again" spotter, or None (a hub mute can then
- def `_build_alarm_controller` (5427-5459): ALARM-PLAY-01. No daemon volume seam exists on this body yet, so the
- def `_alarm_backstop` (5462-5467)
- def `_detector_ready` (5470-5473): True once the face model is loaded, so "I see nobody" is a real answer.
- def `_wire_orientation` (5476-5542): Pose faces, lines, screen rotation and the motion hold for the unit's orientation events.
- def `_remote_forced_off` (5545-5548)
- def `_configured_hub_url` (5551-5561): The hub address: MAIPAI_HUB_URL, else `[home] url` in robot.toml (StackChan only).
- def `_start_wake_word_maker` (5564-5580): The wake word maker's routes, only when it is switched on (nothing is imported otherwise).
- def `_start_interpreter` (5583-5597): The interpreter's dashboard page, only when it is switched on (nothing is imported otherwise). The b
- def `_pantry_window` (5600-5606): The refill window: the owner's quiet hours when they are set, else 02:00 to 05:00 (decision 35).
- def `_leave_stock_units` (5609-5618): The person left the stock route on the Brain page: each connected unit that has the tool erases its 
- def `_start_language_coach` (5621-5661): The language coach's pages and routes, only when it is switched on (nothing is imported otherwise). 
- def `_start_pantry` (5664-5722): The content pantry's routes and its model, only when it is switched on (nothing is imported otherwis
- def `_start_coding_companion` (5725-5757): The coding companion's endpoint, only when it is switched on (nothing is imported or opened otherwis
- def `_lan_address` (5760-5771): This computer's address on the local network (the one a phone on the same Wi-Fi can reach).
- def `_update_check` (5774-5800): The image check of the host's update path. A 120-byte package carries a build number that has to be 
- def `_note_child` (5822-5831): Home says a child is (or is no longer) near a unit: the command bus limits the model's sounds.
- def `_no_hub_configured` (5834-5850): No Home to talk to: no hub URL is set and the owner did not choose brain "home".
- def `_start_robot_checkin` (5853-6051): Report the connected StackChan to the hub: address, firmware, memory, boot reason.
- def `_hub_credentials_reader` (6054-6072): Build a live credentials reader that retains the last good URL.
- def `_load_yunet_model` (6075-6079): The verified YuNet file: from the local model cache, else synced from the paired hub.
- def `_load_pinned_model` (6082-6098): A verified pinned model file: from the local cache, else synced from the paired hub.
- def `_effective_idle_level` (6101-6103): The idle level acted on: Home's default "calm" counts as "still".
- def `_command_credentials` (6106-6118): The command channel's reader: ``(base_url, session_cookie)``, in that order.
- def `_has_stored_pairing` (6121-6126)
- def `_clock_synced` (6129-6132): ROBOT-TIME-01: false until the first contact with the hub since boot.
- def `run_paired_body` (6135-6309): The real boot path: hold neutral until G4's link reports paired,
- def `_alarm_control` (6312-6318): Voice alarms and timers, run through the unit's own timers (None when the timer service is off).
- def `_clock_setter` (6353-6355): A hosted body (StackChan) never sets its host computer's clock and never runs sudo.

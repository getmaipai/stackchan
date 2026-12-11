# app.py map (generated, do not edit)

Classes and functions of `host/maipai_body/app.py` (6088 lines) with line spans. Regenerate: `python3 scripts/make-app-map.py`.

## class `StackChanBehavior` (lines 228-2218): Shared expression and bounded anonymous tracking for an attached StackChan.
- def `__init__` (231-492)
- def `presence_thread_alive` (495-496)
- def `_with_lease` (498-510)
- def `hold_pose` (512-514): Keep the post-turn settle from undoing a head pose the person just asked for.
- def `render_primitive` (516-529)
- def `_unit_firmware_version` (531-535): The firmware version the unit reported, or None before its first report.
- def `note_listen_start` (537-540): Called at once, on the turn's own thread, when a listen opens: the face and phase events reach this
- def `_is_listening` (542-547)
- def `render_turn_state` (549-669)
- def `start_presence` (671-686)
- def `_presence_loop` (688-748)
- def `post_scene` (750-792): Send Home one camera picture now and then so it can describe the room (never in a turn).
- def `_post_scene_now` (794-804)
- def `vision_ask` (806-846): Post a picture for a question about what it sees; True when Home described it.
- def `search_tick` (855-1017): Drive a look around, or start one when the picture calls for it (presence loop).
- def `_look_ready` (1023-1025)
- def `_tracker_ready` (1027-1036): The tracker can run: the Look model is loaded (bodies and faces), or at least the face
- def `_tracker_tick` (1038-1074): Feed the tracker the newest look and perform what it asks. True when it has the head
- def `_tracker_start` (1076-1080): Begin an attempt on a person someone else already found (the speaker turn, the sweep).
- def `_tracker_apply` (1082-1127)
- def `_log_tracker` (1129-1135)
- def `_false_person_tick` (1137-1158): Count looks with a person box while no face is seen; one line per window without a
- def `find_person` (1163-1175): The person asked the robot to turn to them ("turn to me", "find me", "I'm down here").
- def `search_after_set_down` (1177-1189): MOVE-SCENE-05: the unit was handled and is down. Start the 0.2.59 look for a face once
- def `_react_at_once` (1193-1216): Move now, before any frame can be seen (the camera is paused while the unit listens
- def `face_yaw` (1218-1228): Yaw in degrees (left negative) toward the face seen a moment ago, or None.
- def `_point_at_face` (1230-1253)
- def `_start_asked_search` (1255-1271)
- def `_tell_not_found` (1273-1282)
- def `_note_room` (1284-1307): Learn the empty room while nobody seems to be there; measure how the newest picture
- def `_note_own_move` (1309-1311): The head is being moved by the robot itself: the picture will move for a moment.
- def `head_moved_ago` (1313-1319): Seconds since the robot last moved its own head (None if it has not).
- def `_real_motion_age` (1321-1333): Seconds since something other than the robot's own head move stirred the picture.
- def `_still_look_due` (1335-1349): May a look started only by the picture differing from the room run now? Not inside
- def `_wake_look_local_block` (1353-1374): Why the head must not look around now, from what the host itself knows ("" when free). No camera fra
- def `_wake_look_allowed` (1376-1396): Every gate for the look on the wake word, then the once-per-15-s allowance (taken here). The caller 
- def `_start_wake_look` (1398-1406): After the glance up: the pan runs in its own thread so the turn is never held up.
- def `stop_wake_look` (1408-1413): End the pan at once (a touch, the reply, the turn's end); the head stays where it is and the settle 
- def `_wake_look_run` (1415-1450)
- def `_glance_up_for_speaker` (1452-1474): Someone spoke and no face is in view: a brisk, smooth glance up now (the camera is
- def `_search_pose` (1476-1488)
- def `_move_head_slowly` (1490-1510): One eased move at the servo's slowest setting; inside a turn the turn holds the lease.
- def `_end_search` (1512-1566)
- def `dark_confirmed` (1568-1571)
- def `light_now` (1573-1588): The light bucket the robot stands behind: a "dark" from a picture with no detail waits
- def `light_for_sight` (1590-1597): The bucket for a spoken light question, from the newest picture (up to a minute old).
- def `watch_for_faces` (1599-1683): Look for a face in the unit's latest camera frame about twice a second.
- def `_person_hint` (1685-1687): The detector's best person score on the newest look (below the box threshold).
- def `_note_sees` (1689-1717): What the camera sees now, for the ring: a face, a person box, a possible person (a
- def `face_age` (1719-1721): Seconds since a face was last seen, or None if none has been.
- def `_rest_at_home` (1723-1736): After the neutral settle, ease the head to the home pose when that is not straight ahead.
- def `_turn_toward_face` (1738-1759): On listen start, turn toward the face seen a moment ago and hold the turn through the
- def `_turn_toward_person` (1761-1792): No fresh face at listen start, but the Look detector saw a body a moment ago: one brisk
- def `_may_follow` (1794-1802)
- def `greet` (1804-1817): A gesture greeting: a happy face for a moment, and a nod when the head may move.
- def `reaction_blocked` (1819-1821): True while the robot is thinking or speaking: a touch reaction is not shown then.
- def `_motion_hold_reason` (1823-1832): Why no move may be asked now (held or carried, or the battery hold), else "". The unit refuses such 
- def `show_face` (1834-1853): Show a face for a moment; the face watchdog puts the idle face back.
- def `wake_on_touch` (1855-2096): Read the unit's touch, swipe and shake events; wake a sleeper, tell the reactions.
- def `extra_unit_tick` (2098-2113): One pass for a unit after the first (docs/plan/per-unit-behavior.md): touch, reactions, orientation,
- def `_note_unit_aec` (2115-2119): The unit's own echo canceller is running (its trace or wake report says so).
- def `_warn_limited` (2121-2127): One warning with its traceback per minute per cause: a loop that fails five times a
- def `face_watchdog` (2129-2160): Never leave the face stuck (eyes shut, mouth open) after a lost frame or an odd exit.
- def `unit_connected` (2162-2164): The unit (re)connected: it boots awake, so the rest clock must not count its time off.
- def `rest_step` (2166-2189): One pass of the rest policy: drop the head and sleepy face after a long quiet spell.
- def `_rest_head_held` (2191-2195): True while the rest head pose must wait: at listen start of a wake from rest, and during listening.
- def `stop_presence` (2197-2206)
- def `close` (2208-2218)

## class `StackChanBody` (lines 3697-3711): What the StackChan body is made of before its services start: the two servers, the pairing and link 

## class `LinkStack` (lines 4580-4587): The hub link and the offline ladder over it, built together.

## class `_SleepAuto` (lines 5045-5056): SLEEP-AUTO-01's pieces, so `apply_settings` can reach the live policy.
- def `apply_settings` (5052-5056)

## class `_AlarmSpeaker` (lines 5128-5151): The alarm's `AlarmPlayer`: a fixed chime and bundle clips through the
- def `__init__` (5132-5134)
- def `_speaker` (5136-5137)
- def `chime` (5139-5142)
- def `clips` (5144-5148)
- def `stop` (5150-5151)

## class `_UpdateBuilds` (lines 5531-5547): The highest update build number this host has accepted, kept in a small file (anti-rollback on the h
- def `__init__` (5534-5535)
- def `highest` (5537-5542)
- def `record` (5544-5547)

## class `_UnitAlarms` (lines 5940-5969): Voice alarms and timers for several units: each unit's own AlarmControl over that unit's own timer s
- def `__init__` (5944-5946)
- def `_for` (5948-5959)
- def `parse` (5961-5963)
- def `run` (5965-5969)

## class `MaiPaiBody` (lines 5977-6063): The MaiPai body, run by the daemon as its one app.
- def `__init__` (5982-6013)
- def `run` (6015-6063): Run the body: install the SIGINT handler, start the hub link

## module functions

- def `_reaction_kind` (189-196): What the reactions hear: a head touch the unit confirmed with its motion sensor (firmware
- def `_stackchan_selected` (199-203): Whether this Bot process is configured to serve a StackChan body.
- def `_no_hub_discovery` (206-208): An explicit Home URL is the configured trust anchor for sidecars.
- def `_start_stackchan_night` (2221-2345): BOT-FACE-NIGHT-01: the face color and night rule on a StackChan.
- def `_unit_not_upright` (2348-2353)
- def `_unit_muted` (2356-2358): The unit's hard mute; False before the privacy state is wired (and in tests).
- def `_wire_power` (2361-2386): The host's idle-motion rule (power_idle.py): follows night and the configured level, re-asserts afte
- def `_wire_light_and_health` (2389-2489): The ring light service, the e-stop recovery loop, the camera cue, and the unit-event routing (self-h
- def `_wire_hub_services` (2492-2998): The hub-facing StackChan services: head, brightness and volume commands, timers and announcements, t
- def `_wire_shortcuts` (3001-3012): The Shortcuts page (firmware patch SC01): a press on the first unit and on every other unit reaches 
- def `_note_away` (3015-3019): A `ws_away_notice {away_s}` event from a unit: it showed its banner after the host was out of reach 
- def `_wire_privacy` (3022-3111): Mute, vision off and full quiet (firmware 105 to 108, docs/dev/history/stackchan-mute-2026-11-13.md)
- def `_wire_timers_and_announcements` (3114-3293): On-unit timers and hub announcements: the hub commands that drive them.
- def `_wire_sounds` (3296-3337): The unit's own sounds from the host side (firmware patches 115 to 118, sounds.py).
- def `_face_service` (3340-3351): One FaceService for this host: the unit's face tools through the live voice link.
- def `_unit_extras` (3354-3370): One UnitExtras for this host: word reactions, clock and zone, network test and unit
- def `_device_tool_reply` (3373-3386): One unit tool call for the settings page. A unit that is not connected or did not answer is
- def `_unit_plays_thinking_tone` (3389-3395): True when the unit's own thinking tone is on and its firmware has it (so the host adds none).
- def `_local_synth` (3398-3405): The host's own local voice for rendering filler sounds, or None when no local speech server is set.
- def `_unit_call` (3408-3415): The unit tool call every settings-page service shares: a unit that is not connected counts as lost.
- def `_unit_remote` (3418-3447): The Remote page's actions. The camera button works only when the unit has the camera build: a unit t
- def `_picture_service` (3450-3460): One PictureService for this host: the owner's picture faces, sent through the live voice link.
- def `_turn_sink` (3463-3522): One turn event: move the face and set the ring's funnel state (the light standard).
- async def `_start_encrypted_listeners` (3525-3561): Open the encrypted ports next to the plain ones, on every interface (LAN and tailnet alike).
- def `_wire_firmware_update` (3564-3692): The signed-update path from Home to the unit: ask, download, verify (key and build number), serve on
- def `_build_stackchan_body` (3714-3823)
- async def `_serve_stackchan_channels` (3826-3944)
- def `_start_discovery_advert` (3947-3956): The mDNS advertisement of the voice server on the home network (discovery_advert.py); None when ``[d
- def `_wire_look_owner` (3962-4001): Who turns toward faces (look_owner.py): the heartbeat that holds the unit's owner lease while the Ho
- def `_wire_brain_page` (4004-4044): The Brain page and the first-run page (brain_setup): three ways to get a brain; starts the local mod
- def `_quiet_registry_values` (4047-4067): A unit's saved quiet schedule and "Quiet now" as the registry keys the sound service and the night r
- def `_wire_idle_setting` (4070-4162): The page's "Idle movement" (off, calm, lively; default off) sets the one idle level every
- def `_wire_installed_sets` (4165-4198): The 'On my robot' page: per-robot installed sets, the first-run defaults, and a retry loop for a rob
- def `_wire_assets` (4206-4224): Signed, ranged, cacheable delivery of the packs a unit is meant to hold (assets.py): a unit gets onl
- def `_start_settings_page` (4230-4441): Serve the core settings page from the live host (loopback, port 8051; 0 turns it off).
- def `_react_hook` (4444-4448): The recorded-moves reaction hook of the Reachy body (MOVES-01); the StackChan host never loads the m
- def `_run_stackchan_service` (4451-4477)
- def `_app_version` (4493-4500): The installed `maipai-bot` version, or None when the package is not
- def `_data_dir` (4503-4505)
- def `_default_pairing_path` (4508-4509)
- def `_default_models_cache_dir` (4512-4513)
- def `_warm_stop_words_at_start` (4516-4529): Load and warm the one stop-word spotter in the background so no reply pays for it.
- def `_sigint_handler` (4545-4552): Return a handler that turns SIGINT into a normal stop_event.set().
- def `_log_state` (4555-4556)
- def `_sleep_after_s` (4562-4576): LINK-STATE-01's "after N minutes" setting, from the environment (no
- def `_build_link_stack` (4590-4639): LINK-STATE-01's wiring. Rung 1's recognizer and router are left
- def `_knock_hooks` (4642-4658): KNOCK-01's two hooks: the robot sleeps in the ladder's `sleeping` phase,
- def `_link_state_payload` (4661-4674): The settings page's frame: pairing as before, plus the ladder's phase
- def `_clip_speaker` (4677-4684): The offline clip speaker, or None while the bundle is not released
- def `_hold_neutral` (4687-4697): goto neutral, then hold - the floor `run_paired_body` starts
- def `_start_eyes` (4700-4710): The Reachy Eyes, or a null indicator when they cannot be started. An
- def `_attach_motor_safety` (4713-4745): SETTLE-GATE and MOTOR-RECOVER-01: every head command goes through the gate,
- def `_attach_eyes` (4748-4768): EYES-02: the one tap every mic open and frame read goes through, and the
- def `_host_values` (4777-4794): The robot.* values the host reads: what the dashboard saved (speech delivery, rest times, battery wa
- def `_eyes_settings` (4797-4801): The eyes' settings from the hub's settings frame; declared defaults before it.
- def `_eyes_presence` (4804-4806): Age-band presence is supplied by Home; unknown is the safe interim value.
- def `_build_conversation_loop` (4809-5011): Real construction, once paired: everything G9's `ConversationLoop`
- def `motor_reboot_handler` (5014-5029): The hub's `motor_reboot` (spec-v0.1.151): sent only after an adult said yes on the
- def `_build_attention` (5032-5041): S-EXPR-04: our own gaze and idle layers instead of the daemon's tracker.
- def `_build_sleep_auto` (5059-5073): SLEEP-AUTO-01: dark-and-quiet and quiet-hours sleep. Off unless
- def `_build_touch_detector` (5076-5083): TOUCH-01: an antenna push acknowledges, or wakes a sleeping robot. Off unless
- def `_build_offer_engine` (5086-5102): OFFER-01: the local spotter for the offer window, or None (offers are then
- def `_build_unmute_listener` (5105-5125): MUTE-LOCAL-01: the on-robot "listen again" spotter, or None (a hub mute can then
- def `_build_alarm_controller` (5154-5186): ALARM-PLAY-01. No daemon volume seam exists on this body yet, so the
- def `_alarm_backstop` (5189-5194)
- def `_detector_ready` (5197-5200): True once the face model is loaded, so "I see nobody" is a real answer.
- def `_wire_orientation` (5203-5263): Pose faces, lines, screen rotation and the motion hold for the unit's orientation events.
- def `_remote_forced_off` (5266-5269)
- def `_configured_hub_url` (5272-5282): The hub address: MAIPAI_HUB_URL, else `[home] url` in robot.toml (StackChan only).
- def `_start_wake_word_maker` (5285-5302): The wake word maker's routes, only when it is switched on (nothing is imported otherwise).
- def `_start_interpreter` (5305-5320): The interpreter's dashboard page, only when it is switched on (nothing is imported otherwise). The b
- def `_pantry_window` (5323-5329): The refill window: the owner's quiet hours when they are set, else 02:00 to 05:00 (decision 35).
- def `_leave_stock_units` (5332-5341): The person left the stock route on the Brain page: each connected unit that has the tool erases its 
- def `_start_language_coach` (5344-5386): The language coach's pages and routes, only when it is switched on (nothing is imported otherwise). 
- def `_start_pantry` (5389-5449): The content pantry's routes and its model, only when it is switched on (nothing is imported otherwis
- def `_start_coding_companion` (5452-5485): The coding companion's endpoint, only when it is switched on (nothing is imported or opened otherwis
- def `_lan_address` (5488-5499): This computer's address on the local network (the one a phone on the same Wi-Fi can reach).
- def `_update_check` (5502-5528): The image check of the host's update path. A 120-byte package carries a build number that has to be 
- def `_note_child` (5550-5559): Home says a child is (or is no longer) near a unit: the command bus limits the model's sounds.
- def `_no_hub_configured` (5562-5578): No Home to talk to: no hub URL is set and the owner did not choose brain "home".
- def `_start_robot_checkin` (5581-5670): Report the connected StackChan to the hub: address, firmware, memory, boot reason.
- def `_hub_credentials_reader` (5673-5691): Build a live credentials reader that retains the last good URL.
- def `_load_yunet_model` (5694-5698): The verified YuNet file: from the local model cache, else synced from the paired hub.
- def `_load_pinned_model` (5701-5717): A verified pinned model file: from the local cache, else synced from the paired hub.
- def `_effective_idle_level` (5720-5722): The idle level acted on: Home's default "calm" counts as "still".
- def `_command_credentials` (5725-5737): The command channel's reader: ``(base_url, session_cookie)``, in that order.
- def `_has_stored_pairing` (5740-5745)
- def `_clock_synced` (5748-5751): ROBOT-TIME-01: false until the first contact with the hub since boot.
- def `run_paired_body` (5754-5928): The real boot path: hold neutral until G4's link reports paired,
- def `_alarm_control` (5931-5937): Voice alarms and timers, run through the unit's own timers (None when the timer service is off).
- def `_clock_setter` (5972-5974): A hosted body (StackChan) never sets its host computer's clock and never runs sudo.

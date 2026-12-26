# app.py map (generated, do not edit)

Classes and functions of `host/maipai_body/app.py` (5859 lines) with line spans. Regenerate: `python3 scripts/make-app-map.py`.

## class `_AppRunner` (lines 83-95): The small runner the host program starts: it builds the app, runs it and stops it.
- def `__init__` (88-89)
- def `wrapped_run` (91-92)
- def `stop` (94-95)

## class `StackChanBehavior` (lines 144-2380): Shared expression and bounded anonymous tracking for an attached StackChan.
- def `__init__` (147-416)
- def `presence_thread_alive` (419-420)
- def `_with_lease` (422-434)
- def `hold_pose` (436-438): Keep the post-turn settle from undoing a head pose the person just asked for.
- def `suppression_context` (440-448): What withholds an expression right now, for the shared suppression rule: a live safety alarm holds e
- def `render_primitive` (450-465)
- def `_unit_firmware_version` (467-471): The firmware version the unit reported, or None before its first report.
- def `note_listen_start` (473-476): Called at once, on the turn's own thread, when a listen opens: the face and phase events reach this
- def `_is_listening` (478-483)
- def `render_turn_state` (485-606)
- def `start_presence` (608-623)
- def `_presence_loop` (625-685)
- def `post_scene` (687-729): Send Home one camera picture now and then so it can describe the room (never in a turn).
- def `_post_scene_now` (731-741)
- def `vision_ask` (743-783): Post a picture for a question about what it sees; True when Home described it.
- def `search_tick` (792-954): Drive a look around, or start one when the picture calls for it (presence loop).
- def `_look_ready` (960-962)
- def `_tracker_ready` (964-973): The tracker can run: the Look model is loaded (bodies and faces), or at least the face
- def `_tracker_tick` (975-1011): Feed the tracker the newest look and perform what it asks. True when it has the head
- def `_tracker_start` (1013-1017): Begin an attempt on a person someone else already found (the speaker turn, the sweep).
- def `_tracker_apply` (1019-1064)
- def `_log_tracker` (1066-1072)
- def `_false_person_tick` (1074-1095): Count looks with a person box while no face is seen; one line per window without a
- def `find_person` (1100-1112): The person asked the robot to turn to them ("turn to me", "find me", "I'm down here").
- def `search_after_set_down` (1114-1126): MOVE-SCENE-05: the unit was handled and is down. Start the 0.2.59 look for a face once
- def `_react_at_once` (1130-1153): Move now, before any frame can be seen (the camera is paused while the unit listens
- def `face_yaw` (1155-1165): Yaw in degrees (left negative) toward the face seen a moment ago, or None.
- def `_point_at_face` (1167-1190)
- def `_start_asked_search` (1192-1208)
- def `_tell_not_found` (1210-1219)
- def `_note_room` (1221-1244): Learn the empty room while nobody seems to be there; measure how the newest picture
- def `_note_own_move` (1246-1248): The head is being moved by the robot itself: the picture will move for a moment.
- def `head_moved_ago` (1250-1256): Seconds since the robot last moved its own head (None if it has not).
- def `_real_motion_age` (1258-1270): Seconds since something other than the robot's own head move stirred the picture.
- def `_still_look_due` (1272-1286): May a look started only by the picture differing from the room run now? Not inside
- def `_wake_look_local_block` (1290-1311): Why the head must not look around now, from what the host itself knows ("" when free). No camera fra
- def `_wake_look_allowed` (1313-1333): Every gate for the look on the wake word, then the once-per-15-s allowance (taken here). The caller 
- def `_start_wake_look` (1335-1343): After the glance up: the pan runs in its own thread so the turn is never held up.
- def `stop_wake_look` (1345-1350): End the pan at once (a touch, the reply, the turn's end); the head stays where it is and the settle 
- def `_wake_look_run` (1352-1387)
- def `hand_holding` (1391-1393): True while an open palm keeps the head still.
- def `hand_eligible` (1395-1410): Whether a camera frame may go to Home for hand reading: awake, no turn, camera on, and a person in v
- def `hand_wave` (1412-1422): A wave: greet back with the happy face for a moment, and a nod when the head may move. Never a spoke
- def `hand_hold_still` (1424-1433): An open palm: stop looking about and keep the head still for a while.
- def `shared_look_block` (1437-1441): Why the head must not glance where a person looks ("" when free).
- def `stare_wake_block` (1443-1453): Why a held look must not open the microphone now ("" when free).
- def `room_survey_block` (1455-1467): Why the robot may not look around the room for Home now ("" when free).
- def `room_survey_move` (1469-1474): One slow head turn of the room survey, through the head gate. Raises when the head may not move.
- def `room_survey_grab` (1476-1480): One fresh camera picture for the survey, or None. The frame is not kept.
- def `home_cue_turn` (1482-1498): One small head move for a cue Home raised in a turn, through the head gate and the lease. True when 
- def `shared_look_pose` (1500-1503): Where the head points now, (yaw, pitch up) in degrees, as the person tracker remembers it.
- def `shared_look_turn` (1505-1522): One smooth head turn for the shared look, through the head gate and the lease. True when the head mo
- def `shared_look_picture` (1524-1533): Send Home one picture of where the person was looking, tagged with the direction. The frame is not k
- def `_glance_up_for_speaker` (1535-1557): Someone spoke and no face is in view: a brisk, smooth glance up now (the camera is
- def `_search_pose` (1559-1571)
- def `_move_head_slowly` (1573-1593): One eased move at the servo's slowest setting; inside a turn the turn holds the lease.
- def `_end_search` (1595-1649)
- def `dark_confirmed` (1651-1654)
- def `light_now` (1656-1671): The light bucket the robot stands behind: a "dark" from a picture with no detail waits
- def `light_for_sight` (1673-1680): The bucket for a spoken light question, from the newest picture (up to a minute old).
- def `watch_for_faces` (1682-1770): Look for a face in the unit's latest camera frame about twice a second.
- def `_person_hint` (1772-1774): The detector's best person score on the newest look (below the box threshold).
- def `_note_sees` (1776-1804): What the camera sees now, for the ring: a face, a person box, a possible person (a
- def `face_age` (1806-1808): Seconds since a face was last seen, or None if none has been.
- def `_rest_at_home` (1810-1823): After the neutral settle, ease the head to the home pose when that is not straight ahead.
- def `_turn_toward_face` (1825-1846): On listen start, turn toward the face seen a moment ago and hold the turn through the
- def `_turn_toward_person` (1848-1879): No fresh face at listen start, but the Look detector saw a body a moment ago: one brisk
- def `_may_follow` (1881-1889)
- def `greet` (1891-1907): A gesture greeting: a happy face for a moment, and a nod when the head may move.
- def `greeted_at` (1909-1911): Monotonic seconds when the last greeting face was shown, or None if there was none.
- def `reaction_blocked` (1913-1915): True while the robot is thinking or speaking: a touch reaction is not shown then.
- def `notify_gesture_command` (1917-1929): Home's wordless gesture (a nod for an arrival, a perk for something worth a glance): the shared rule
- def `fallen_reason` (1931-1947): Why the unit lies or hangs wrong (fallen, upside down, on its side, not upright), else "".
- def `_motion_hold_reason` (1949-1963): Why no move may be asked now (held or carried, or the battery hold), else "". The unit refuses such 
- def `show_face` (1965-1984): Show a face for a moment; the face watchdog puts the idle face back.
- def `wake_on_touch` (1986-2233): Read the unit's touch, swipe and shake events; wake a sleeper, tell the reactions.
- def `extra_unit_tick` (2235-2250): One pass for a unit after the first (docs/plan/per-unit-behavior.md): touch, reactions, orientation,
- def `_note_unit_aec` (2252-2256): The unit's own echo canceller is running (its trace or wake report says so).
- def `_warn_limited` (2258-2264): One warning with its traceback per minute per cause: a loop that fails five times a
- def `face_watchdog` (2266-2297): Never leave the face stuck (eyes shut, mouth open) after a lost frame or an odd exit.
- def `unit_connected` (2299-2301): The unit (re)connected: it boots awake, so the rest clock must not count its time off.
- def `body_asleep` (2303-2305): True while the rest policy has the head down (drowsy or asleep). Speech waits on this (announce.py, 
- def `say_awake` (2307-2318): The one gate for speech that is not a turn (timers, sounds): wake first, confirm, then speak; never 
- def `speech_tucked` (2320-2322): True while carried, held or fallen (the unit's own detection): speech must not wake or move the head
- def `wake_for_speech` (2324-2326): Something needs the robot to speak: count it as a person's activity, so the rest policy wakes it and
- def `rest_step` (2328-2351): One pass of the rest policy: drop the head and sleepy face after a long quiet spell.
- def `_rest_head_held` (2353-2357): True while the rest head pose must wait: at listen start of a wake from rest, and during listening.
- def `stop_presence` (2359-2368)
- def `close` (2370-2380)

## class `StackChanBody` (lines 3958-3972): What the StackChan body is made of before its services start: the two servers, the pairing and link 

## class `LinkStack` (lines 4885-4892): The hub link and the offline ladder over it, built together.

## class `_UpdateBuilds` (lines 5360-5376): The highest update build number this host has accepted, kept in a small file (anti-rollback on the h
- def `__init__` (5363-5364)
- def `highest` (5366-5371)
- def `record` (5373-5376)

## class `_UnitAlarms` (lines 5730-5759): Voice alarms and timers for several units: each unit's own AlarmControl over that unit's own timer s
- def `__init__` (5734-5736)
- def `_for` (5738-5749)
- def `parse` (5751-5753)
- def `run` (5755-5759)

## class `MaiPaiBody` (lines 5767-5834): The MaiPai body: the hub link and this robot's service.
- def `__init__` (5770-5801)
- def `run` (5803-5834): Run the body: install the SIGINT handler, start the hub link

## module functions

- def `_reaction_kind` (105-112): What the reactions hear: a head touch the unit confirmed with its motion sensor (firmware
- def `_stackchan_selected` (115-119): Whether this Bot process is configured to serve a StackChan body.
- def `_no_hub_discovery` (122-124): An explicit Home URL is the configured trust anchor for sidecars.
- def `_start_stackchan_night` (2383-2513): BOT-FACE-NIGHT-01: the face color and night rule on a StackChan.
- def `_turn_active` (2516-2518)
- def `_unit_not_upright` (2521-2526)
- def `_unit_muted` (2529-2531): The unit's hard mute; False before the privacy state is wired (and in tests).
- def `_wire_power` (2534-2560): The host's idle-motion rule (power_idle.py): follows night and the configured level, re-asserts afte
- def `_wire_light_and_health` (2563-2663): The ring light service, the e-stop recovery loop, the camera cue, and the unit-event routing (self-h
- def `_wire_hub_services` (2666-3192): The hub-facing StackChan services: head, brightness and volume commands, timers and announcements, t
- def `_wire_shortcuts` (3195-3206): The Shortcuts page (firmware patch SC01): a press on the first unit and on every other unit reaches 
- def `_note_away` (3209-3213): A `ws_away_notice {away_s}` event from a unit: it showed its banner after the host was out of reach 
- def `_wire_privacy` (3216-3305): Mute, vision off and full quiet (firmware 105 to 108, docs/dev/history/stackchan-mute-2026-11-13.md)
- def `_wire_timers_and_announcements` (3308-3493): On-unit timers and hub announcements: the hub commands that drive them.
- def `_wire_safety_alarm` (3496-3562): Home's safety alarm (bodies/stackchan/safety_alarm.py): the hub's ``alarm`` command, its settings an
- def `_wire_sounds` (3565-3606): The unit's own sounds from the host side (firmware patches 115 to 118, sounds.py).
- def `_face_service` (3609-3619): One FaceService for this host: the unit's face tools through the live voice link.
- def `_unit_extras` (3622-3637): One UnitExtras for this host: word reactions, clock and zone, network test and unit
- def `_device_tool_reply` (3640-3652): One unit tool call for the settings page. A unit that is not connected or did not answer is
- def `_unit_plays_thinking_tone` (3655-3661): True when the unit's own thinking tone is on and its firmware has it (so the host adds none).
- def `_local_synth` (3664-3671): The host's own local voice for rendering filler sounds, or None when no local speech server is set.
- def `_unit_call` (3674-3680): The unit tool call every settings-page service shares: a unit that is not connected counts as lost.
- def `_unit_remote` (3683-3711): The Remote page's actions. The camera button works only when the unit has the camera build: a unit t
- def `_picture_service` (3714-3723): One PictureService for this host: the owner's picture faces, sent through the live voice link.
- def `_turn_sink` (3726-3783): One turn event: move the face and set the ring's funnel state (the light standard).
- async def `_start_encrypted_listeners` (3786-3822): Open the encrypted ports next to the plain ones, on every interface (LAN and tailnet alike).
- def `_wire_firmware_update` (3825-3953): The signed-update path from Home to the unit: ask, download, verify (key and build number), serve on
- def `_build_stackchan_body` (3975-4119)
- async def `_serve_stackchan_channels` (4122-4257)
- def `_start_discovery_advert` (4260-4269): The mDNS advertisement of the voice server on the home network (discovery_advert.py); None when ``[d
- def `_wire_look_owner` (4275-4314): Who turns toward faces (look_owner.py): the heartbeat that holds the unit's owner lease while the Ho
- def `_wire_brain_page` (4317-4357): The Brain page and the first-run page (brain_setup): three ways to get a brain; starts the local mod
- def `_quiet_registry_values` (4360-4380): A unit's saved quiet schedule and "Quiet now" as the registry keys the sound service and the night r
- def `_wire_idle_setting` (4383-4475): The page's "Idle movement" (off, calm, lively; default off) sets the one idle level every
- def `_wire_installed_sets` (4478-4511): The 'On my robot' page: per-robot installed sets, the first-run defaults, and a retry loop for a rob
- def `_wire_assets` (4519-4537): Signed, ranged, cacheable delivery of the packs a unit is meant to hold (assets.py): a unit gets onl
- def `_start_settings_page` (4543-4753): Serve the core settings page from the live host (loopback, port 8051; 0 turns it off).
- def `_run_stackchan_service` (4758-4784)
- def `_declared_capabilities` (4793-4797): The capability names this body declares, sorted: sent in every state frame so Home adds the body blo
- def `_app_version` (4800-4807): The installed `maipai-bot` version, or None when the package is not
- def `_data_dir` (4810-4812)
- def `_default_pairing_path` (4815-4816)
- def `_default_models_cache_dir` (4819-4820)
- def `_warm_stop_words_at_start` (4823-4836): Load and warm the one stop-word spotter in the background so no reply pays for it.
- def `_sigint_handler` (4852-4859): Return a handler that turns SIGINT into a normal stop_event.set().
- def `_sleep_after_s` (4867-4881): LINK-STATE-01's "after N minutes" setting, from the environment (no
- def `_build_link_stack` (4895-4944): LINK-STATE-01's wiring. Rung 1's recognizer and router are left
- def `_link_state_payload` (4949-4962): The settings page's frame: pairing as before, plus the ladder's phase
- def `_host_values` (4981-4998): The robot.* values the host reads: what the dashboard saved (speech delivery, rest times, battery wa
- def `_detector_ready` (5027-5030): True once the face model is loaded, so "I see nobody" is a real answer.
- def `_wire_orientation` (5033-5099): Pose faces, lines, screen rotation and the motion hold for the unit's orientation events.
- def `_remote_forced_off` (5102-5105)
- def `_configured_hub_url` (5108-5118): The hub address: MAIPAI_HUB_URL, else `[home] url` in robot.toml (StackChan only).
- def `_start_wake_word_maker` (5121-5137): The wake word maker's routes, only when it is switched on (nothing is imported otherwise).
- def `_start_interpreter` (5140-5154): The interpreter's dashboard page, only when it is switched on (nothing is imported otherwise). The b
- def `_pantry_window` (5157-5163): The refill window: the owner's quiet hours when they are set, else 02:00 to 05:00 (decision 35).
- def `_leave_stock_units` (5166-5175): The person left the stock route on the Brain page: each connected unit that has the tool erases its 
- def `_start_language_coach` (5178-5218): The language coach's pages and routes, only when it is switched on (nothing is imported otherwise). 
- def `_start_pantry` (5221-5279): The content pantry's routes and its model, only when it is switched on (nothing is imported otherwis
- def `_start_coding_companion` (5282-5314): The coding companion's endpoint, only when it is switched on (nothing is imported or opened otherwis
- def `_lan_address` (5317-5328): This computer's address on the local network (the one a phone on the same Wi-Fi can reach).
- def `_update_check` (5331-5357): The image check of the host's update path. A 120-byte package carries a build number that has to be 
- def `_note_child` (5379-5388): Home says a child is (or is no longer) near a unit: the command bus limits the model's sounds.
- def `_no_hub_configured` (5391-5407): No Home to talk to: no hub URL is set and the owner did not choose brain "home".
- def `_on_cable` (5410-5419): Home reads the check-in's ``charging`` as "plugged in": a full battery that rests on its cable still
- def `_start_robot_checkin` (5422-5628): Report the connected StackChan to the hub: address, firmware, memory, boot reason.
- def `_start_clip_watch` (5631-5641): Say the recorded "I lost Home" and "I am back" lines by the shared rules (needs the turn bridge and 
- def `_hub_credentials_reader` (5644-5662): Build a live credentials reader that retains the last good URL.
- def `_load_yunet_model` (5665-5669): The verified YuNet file: from the local model cache, else synced from the paired hub.
- def `_load_pinned_model` (5672-5688): A verified pinned model file: from the local cache, else synced from the paired hub.
- def `_effective_idle_level` (5691-5693): The idle level acted on: Home's default "calm" counts as "still".
- def `_command_credentials` (5696-5708): The command channel's reader: ``(base_url, session_cookie)``, in that order.
- def `_clock_synced` (5713-5716): ROBOT-TIME-01: false until the first contact with the hub since boot.
- def `_alarm_control` (5721-5727): Voice alarms and timers, run through the unit's own timers (None when the timer service is off).
- def `_clock_setter` (5762-5764): A hosted body (StackChan) never sets its host computer's clock and never runs sudo.

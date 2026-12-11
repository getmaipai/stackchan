# Unassigned components: questions for the owner

Generated from the `questions` list in `docs/design/foundation/systems.json` by `scripts/gen-systems.py`. Do not edit. Each line is a tool or build switch whose owner the code does not make clear. Answer one line, then move the item into a component in the manifest; the drift check keeps this list from growing.

## Candidate owner: Animation (`anim`)

- `CONFIG_MAIPAI_FACE_DECOR` (or: character, looks): Which system owns the face decorators (sweat, hearts, tears) that reactions trigger?

## Candidate owner: Diagnostics (`diag`)

- `self.bench.i2c_scan` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?
- `self.bench.ir_rx` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?
- `self.bench.ir_tx` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?
- `self.bench.nfc_probe` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?
- `CONFIG_MAIPAI_BENCH_IR` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?
- `CONFIG_MAIPAI_BENCH_IR_TX` (or: sense, power): Which system is the home for the bench-only I2C, infrared and NFC probes: diag, sense or power?

## Candidate owner: Games (`games`)

- `self.pantry.deny` (or: store): Does the content pantry (jokes, riddles, trivia shelves) belong to games or store?
- `self.pantry.heard` (or: store): Does the content pantry (jokes, riddles, trivia shelves) belong to games or store?
- `self.pantry.status` (or: store): Does the content pantry (jokes, riddles, trivia shelves) belong to games or store?
- `CONFIG_MAIPAI_PANTRY` (or: store): Does the content pantry (jokes, riddles, trivia shelves) belong to games or store?

## Candidate owner: Safeguards (`guard`)

- `self.lock.bench_key` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.bench_touch` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.clear` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.config` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.now` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.set` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `self.lock.status` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?
- `CONFIG_MAIPAI_LOCK` (or: screen, ident): No lock system exists: should the passcode lock live in guard, screen or ident, or become a new system?

## Candidate owner: Hearing (`hear`)

- `self.bench.barge_test` (or: speech, turn): Which system owns talk-over (barge-in) and its bench test: hear, speech or turn?
- `CONFIG_MAIPAI_TALK_OVER` (or: speech, turn): Same answer for the talk-over switches: which system owns talk-over (hear, speech or turn)?
- `CONFIG_MAIPAI_TALK_OVER_AEC` (or: speech, turn): Same answer for the talk-over switches: which system owns talk-over (hear, speech or turn)?
- `self.listen.test` (or: turn, lights): Which system owns the listening cues (sound, ring light and face) that self.listen.test plays?

## Candidate owner: Identity and pairing (`ident`)

- `self.adoption.finish` (or: net, screen): Which system owns the call that ends adoption and clears the Setting me up screen: ident (pairing), net or screen?
- `self.bench.firstrun` (or: screen, character): Which system owns the first-run flow (language, name, mode record and its screen)?
- `self.bench.firstrun_loop` (or: screen, character): Which system owns the first-run flow (language, name, mode record and its screen)?

## Candidate owner: Link to the host (`link`)

- `self.brain.set_route` (or: net, ident): Which system owns the brain route (own host or hosted vendor link) and the cloud test image: link, net or ident?
- `self.brain.status` (or: net, ident): Which system owns the brain route (own host or hosted vendor link) and the cloud test image: link, net or ident?
- `CONFIG_MAIPAI_CLOUDTEST` (or: net, ident): Which system owns the brain route (own host or hosted vendor link) and the cloud test image: link, net or ident?
- `self.remote.action` (or: ident, guard): No remote-control system exists: should remote control and its trust gate live in link, ident or guard?
- `self.remote.history` (or: ident, guard): No remote-control system exists: should remote control and its trust gate live in link, ident or guard?
- `self.remote.say` (or: ident, guard): No remote-control system exists: should remote control and its trust gate live in link, ident or guard?
- `self.remote.say_status` (or: ident, guard): No remote-control system exists: should remote control and its trust gate live in link, ident or guard?
- `self.remote.session` (or: ident, guard): No remote-control system exists: should remote control and its trust gate live in link, ident or guard?
- `CONFIG_MAIPAI_SERIAL_TOOLS` (or: diag): Does the USB serial tool path (@tool lines) belong to link or diag?

## Candidate owner: Extra faces and overlays (`looks`)

- `CONFIG_MAIPAI_PICTURE_FACES` (or: anim): Picture faces were removed (SF209) but the switch remains: assign to looks or anim, or delete it?

## Candidate owner: Motion (`motion`)

- `self.robot.set_idle_motion` (or: character, anim): Who owns the idle random head movement switch: motion, character (idle habits) or anim?

## Candidate owner: Display and touch (`screen`)

- `self.bench.setup_state` (or: ident, net): Which system owns the bench probe that shows each setup screen (screen covers, ident or net)?
- `CONFIG_MAIPAI_BANNER_ROW` (or: anim): Does the banner row switch belong to screen (banner row) or anim (banner tools and glyphs)?

## Candidate owner: Body sense (`sense`)

- `self.motion.force` (or: power, motion): Which system owns the bench tool that forces carried, cable, charge and orientation: sense, power or motion?

## Candidate owner: Speech (`speech`)

- `CONFIG_MAIPAI_OPUS_STACK_PSRAM` (or: hear, guard): Which system owns the audio codec task stack-in-PSRAM option: speech, hear or guard?

## Candidate owner: Storage (`store`)

- `self.pack.begin` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `self.pack.commit` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `self.pack.data` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `self.pack.remove` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `self.pack.status` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `CONFIG_MAIPAI_FACE_PACKS` (or: looks, games): Does the shared pack loader (looks, languages, fillers, sounds, dances, games) belong to store, looks or games?
- `CONFIG_MAIPAI_PARTITION_EXTRA_ASSETS` (or: screen, update): Which system owns the build options that leave stock pictures and the stock text font out of the assets partition?
- `CONFIG_MAIPAI_PARTITION_TEXT_FONT` (or: screen, update): Which system owns the build options that leave stock pictures and the stock text font out of the assets partition?
- `CONFIG_MAIPAI_RESET_ON_DEVICE` (or: ident, screen): Which system owns Reset the device (erases Wi-Fi, pairing, settings): store, ident or screen?

## Candidate owner: Timers (`timers`)

- `self.clock.get` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.clock.set` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.clock.set_zone` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.clock.zones` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.time.get_source` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.time.set_source` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `self.time.status` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?
- `CONFIG_MAIPAI_TZ` (or: net, store): No clock system exists: should the clock, time zone and time source live in timers, net or store, or become a new system?


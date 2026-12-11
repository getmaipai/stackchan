# Faces: Twin Eyes

**Update 2026-11-26 (sprite face).** The sprite face (variants 2 and 3, patches SF255a and SF255b) draws only pictures rendered offline from the Board's numbers, so the glass can be compared with what was approved. Read [glass-fidelity-plan.md](glass-fidelity-plan.md) first.

**Hard rule for every face (owner, 2026-11-26).** A face must never rely on a dark face color with white or red lips. The face field is a bright color that is not a skin tone (yellow, mint, sky, cream) or a black screen that carries only eyes and small features drawn as outlines or shapes. Mouths are small, thin-outlined and simple: no lip band, no white or red lips, no oversized mouth. Red appears only as a small tongue inside an open mouth. No exaggerated lips, no wide-eyed minstrel look, no racial or ethnic caricature cue of any kind. Review a new face against this rule before it is built; `scripts/gen-rubber-hose-cards.py` enforces the color and mouth-size part for the [Rubber hose set](rubber-hose/README.md), which was checked against it (the Twin Eyes cards have no face field and no lips).

**Rubber hose (2026-11-26).** A second face, [rubber-hose/README.md](rubber-hose/README.md): yellow face field, big shiny eyes, freckles, 22 cards, with its own preview.

**Update 2026-11-25.** The default live face is now the tall eyes, built from the owner's Face Design Board (the Eyes only skin), not from these cards. Where a card disagrees with the Board, the Board wins. What was built, the Board checklist and the conflicts: [twin-eyes/tall-eyes.md](twin-eyes/tall-eyes.md). The cards below are secondary design notes for a later preset player.

Status: design. Twin Eyes is a two-eyes face with no mouth by default. It is built from generic parts and reusable motion presets, so other faces can reuse them. The owner asked for it on 2026-11-25. Nothing is in the pack or the firmware yet.

See it move: open [twin-eyes/preview.html](twin-eyes/preview.html) in a browser (every card, plus the second face).

## Originality note

**What is borrowed (ideas only).** The owner pointed at the LOOI robot, a desk robot whose face is two simple expressive eyes. The only thing taken is the idea level: two simple eyes carry the expression, no mouth or a minimal one. The expression names (idle, blink, look around, happy, sad, angry, surprised, sleepy, love, dizzy, wink, thinking, listening, speaking) are common to every expressive-eyes robot and to our own emotion list. No LOOI image, video, icon, text, sound or shape geometry was downloaded, traced or reused.

**What we invented.**

- Eye shape: the pebble, a squircle that is 8 percent narrower on top (exponent 3.0, egg 0.08).
- Lids as cuts: 70 percent from the top, 30 from the bottom, a rotating upper cut and a bowed lower cut for the happy crescent.
- Our own five easing curves (`glide`, `hush`, `snap`, `settle`, `tick`) and our own timings for every card.
- Lead-eye gaze (40 ms): the eye on the side of travel starts first.
- Clean eyes with no pupil, iris or glint. Special effects (heart, star, spiral, X) are parts that swap into the eye; effects outside the eye (question mark, z, bubble, tear, sweat, sparkle) are their own parts.
- A brow arc and a five-shape mouth curve that share one stroke weight and round ends.
- A 17-token amber and aubergine palette (`dusk`), a green one (`moss`), our token names.
- Everything is parameterized parts and presets, so a second face (Bramble) is data only.

The owner also shared a reference sheet of expression thumbnails (a third-party product sheet). It was used at idea level only, to complete the list of expressions that any expressive-eyes robot has (heart eyes, star eyes, flat-line eyes, wink, question mark, closed arcs, tall bars, happy arcs, spirals, angry slants, tear, half lids, side look, sick, blush). None of its shapes, proportions, colors, glows, palette, head render or icons were copied; our look is our own.

**Credit.** Inspiration for the "two simple eyes" idea: the LOOI desk robot (looirobot.com). No affiliation. No LOOI name, logo or branding is used as ours; the face name is Twin Eyes.

## Research notes (plain facts, with sources)

- The public product page describes "thousands of expressions, behaviors, and tiny reactions", a "Biomimetic Behavior System", and a robot that uses a phone as its screen. It lists no individual expressions. Source: https://looirobot.com/products/looi-robot (read 2026-11-25).
- A web search found no official list of LOOI expressions. Reviews mention idle and reactive behaviors such as dozing, playfulness, excitement and flinching when startled, and a cyan eye color. Source: https://keyirobot.com/blogs/buying-guide/robot-review-does-the-looi-phone-charging-robot-actually-work and https://odditymall.com/phone-powered-desktop-robot/ (search result summaries, not copied).
- So the animation list here comes from our own emotion and state list (`docs/design/emotions-snapshot.json`, the dance words, the live path states), not from LOOI. We chose an amber palette on purpose, not cyan.

## Contents of twin-eyes/

- [parts-and-presets.md](twin-eyes/parts-and-presets.md): the parts, palette, channels, easings.
- [engine-needs.md](twin-eyes/engine-needs.md): what the engine must support, mapped to the 8-step route, and which cards run on existing code.
- [second-face.md](twin-eyes/second-face.md): the Bramble example that reuses the parts.
- [twin-eyes.json](twin-eyes/twin-eyes.json): the same data, machine-readable.
- [preview.html](twin-eyes/preview.html): runs every card.

42 cards. Groups: Idle and blink, Looking, Happy and love, Thinking and surprise, Anger and sadness, Sleep, States, Special effects.

| Card | Group | Trigger | Type | Support today |
|---|---|---|---|---|
| [Idle](twin-eyes/idle.md) | Idle and blink | neutral, nothing else set | loop | existing (Big eyes) |
| [Idle, tall bars](twin-eyes/idle_tall.md) | Idle and blink | idle pose variant (poses rotate about every 30 s) | loop | new |
| [Idle, wide](twin-eyes/idle_wide.md) | Idle and blink | idle pose variant | loop | new |
| [Blink](twin-eyes/blink.md) | Idle and blink | the blink scheduler, a fixed 5000 ms gap on every face (patch SF256); a one-shot on a pat | once | existing (Big eyes) |
| [Double blink](twin-eyes/blink_double.md) | Idle and blink | on wake-word accept only (no random double blinks: the spec has none) | once | new |
| [Look left](twin-eyes/look_left.md) | Looking | a sound or a person on the left; also the host gaze command | once | partial |
| [Look right](twin-eyes/look_right.md) | Looking | a sound or a person on the right; also the host gaze command | once | partial |
| [Look up](twin-eyes/look_up.md) | Looking | a tap on the head, or a person taller than the camera view; also the host gaze command | once | partial |
| [Look down](twin-eyes/look_down.md) | Looking | an object on the desk, or a person seated low; also the host gaze command | once | partial |
| [Look around](twin-eyes/look_around.md) | Looking | idle for more than 20 s with nobody seen | loop | partial |
| [Side look](twin-eyes/side_look.md) | Looking | a question the brain doubts; a person who stands too long | hold | new |
| [Happy arcs](twin-eyes/happy.md) | Happy and love | emotion happy (1), reaction happy | hold | partial |
| [Laugh](twin-eyes/laugh.md) | Happy and love | emotion laughing, reaction laughing | hold | partial |
| [Love (heart eyes)](twin-eyes/love.md) | Happy and love | emotion love, reaction love | hold | partial |
| [Star-struck](twin-eyes/starstruck.md) | Happy and love | a new person recognized, a gift, a game won | hold | new |
| [Wink](twin-eyes/wink.md) | Happy and love | reaction wink, dance wink flag, a long press | once | existing (Big eyes) |
| [Proud](twin-eyes/proud.md) | Happy and love | a task finished, a game won against the robot | hold | new |
| [Shy](twin-eyes/shy.md) | Happy and love | a compliment, a stranger looks long | hold | new |
| [Excited (dance face)](twin-eyes/excited.md) | Happy and love | dance word excited | hold | partial |
| [Thinking (question mark)](twin-eyes/thinking.md) | Thinking and surprise | thinking (brain turn running) | hold | partial |
| [Confused](twin-eyes/confused.md) | Thinking and surprise | a request the brain could not parse | hold | new |
| [Surprised](twin-eyes/surprised.md) | Thinking and surprise | emotion surprised, shocked; a sudden touch or loud sound | hold | partial |
| [Scared](twin-eyes/scared.md) | Thinking and surprise | a loud bang, being picked up fast, a fall | hold | new |
| [Angry](twin-eyes/angry.md) | Anger and sadness | emotion angry (4) | hold | partial |
| [Grumpy](twin-eyes/grumpy.md) | Anger and sadness | a repeated request, low mood setting | hold | new |
| [Sad](twin-eyes/sad.md) | Anger and sadness | emotion sad (3) | hold | partial |
| [Crying (tear)](twin-eyes/crying.md) | Anger and sadness | emotion sad held for more than 20 s; a dropped game | hold | new |
| [Sick](twin-eyes/sick.md) | Anger and sadness | low-power fault state, overheating | hold | new |
| [Low battery](twin-eyes/low_battery.md) | Anger and sadness | battery low (host or unit power report) | hold | partial |
| [Sleepy (zz marks)](twin-eyes/sleepy.md) | Sleep | emotion sleepy (5), tired (7) | loop | existing (Big eyes) |
| [Sleeping (floating z)](twin-eyes/sleeping.md) | Sleep | emotion sleeping (9), closing (8) | hold | existing (Big eyes) |
| [Snooze (bubble)](twin-eyes/snooze.md) | Sleep | sleeping for more than 10 minutes | hold | partial |
| [Yawn](twin-eyes/yawn.md) | Sleep | tired state, every few minutes | once | partial |
| [Wake](twin-eyes/wake.md) | Sleep | wake word while sleeping or sleepy; first screen after boot | once | existing (Big eyes) |
| [Listening](twin-eyes/listening.md) | States | listen detect (wake word heard), until the person stops | hold | new |
| [Speaking](twin-eyes/speaking.md) | States | speaking (voice level from the host) | loop | partial |
| [Quiet (muted or camera off)](twin-eyes/quiet.md) | States | microphone muted, camera off, quiet hours | hold | existing (Big eyes) |
| [Bored (flat lines)](twin-eyes/bored.md) | States | nothing happened for 10 minutes while awake | hold | new |
| [Dance groove](twin-eyes/groove.md) | States | a dance is playing (beat clock from the dance session) | loop | partial |
| [Silly (dance face)](twin-eyes/silly.md) | States | dance word silly | hold | partial |
| [Dizzy (spirals)](twin-eyes/dizzy.md) | Special effects | picked up and shaken, bumped in the accelerometer game | hold | new |
| [X eyes](twin-eyes/x_eyes.md) | Special effects | tipped over, hardware fault, a crash | hold | new |

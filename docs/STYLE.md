# Writing style

0. The project is called "MaiPai for StackChan" in every doc. Say "the robot" for the hardware and "MaiPai Home" for the hub.
1. Write for the robot's owner. Short sentences, plain words, concrete numbers and names.
2. User docs read at grade 6. Developer docs may use technical terms, defined once.
3. Until v1.0.0 ships, user docs describe the finished product and the README carries a Draft notice. Remove the notice at release. Developer docs say what is confirmed on a unit.
4. Every error message says what went wrong and what to do next, in terms the person sees.
5. No em dashes. Use a comma, a period or a colon.
6. No filler vocabulary. The hygiene check lists the banned words.
7. No exclamation points. No rhetorical questions as transitions.
8. Do not mention, compare to or credit other projects. Required notices live only in LICENSE, NOTICE and THIRD-PARTY.md.
   The two upstream firmware bases are named only in `docs/dev/build-from-source.md`.
   One exception (owner rule, 2026-11-15): the README and the getting-started page link the official StackChan project, its docs and its store page, and credit M5Stack as the robot's maker. `docs/user/hardware-and-models.md` may name local model server apps as examples of OpenAI-compatible servers (owner request, 2026-11-15). The one comparison lives in `docs/user/compare.md` (owner request, 2026-11-15): facts only, each taken from the official README or docs and dated, never a claim about what the official firmware lacks that we have not checked.
9. Examples use 192.0.2.x addresses, example.com and persona names. Never real names, addresses or hostnames.
10. Say "snapshots" for camera images, because the resolution is low.
11. MaiPai Home appears only as an optional brain.
12. Docs change in the same commit as the behaviour they describe.
13. Run `bash scripts/check.sh` before landing. It must print "hygiene: ok".

## Lights and sounds

One master page, `docs/user/lights-and-sounds.md`, holds the full table of lights and tones, with a swatch for each. A feature page does not get its own table. It says what the lights and tones do in one plain sentence in the section where the feature is explained, with a tiny inline swatch (`docs/images/light-*.svg`, made by `scripts/make-lights.py`), and links to the master page. A new light or tone is added to the master page in the same commit.

## Scope

MaiPai for StackChan on its own is one thing: a simple, private voice robot. A new feature goes in the core only if the robot can do it with no brain beyond the LLM and it fits that purpose. Everything else, such as cameras, monitoring, remote control, games and integrations, runs with MaiPai Home and carries the `Needs MaiPai Home` tag. Do not grow the core to hold the kitchen sink.

Two rules decide it:

1. **Do the basics well.** The firmware and the local app make the basics work well, privately and locally.
2. **Do not duplicate MaiPai Home.** If MaiPai Home already does an integration, a connection or a feature, we do not build a second copy. We connect to Home. The one carve-out is a basic the robot must do with no brain at all, such as a timer that still rings when the host is off.

## Words to avoid

Do not call the no-hub setup "standalone" in user docs. Say "your own LLM". "Standalone" is design jargon and reads like "stock". The setting value in the docs is `brain = "llm"`.

## Tags

A feature that needs MaiPai Home carries the tag `<span class="home-tag">Needs MaiPai Home</span>` where it is first described (heading line or feature list) and in the compare table. The site draws it as a small label. On GitHub it shows as plain text.

A feature that is designed but not built carries `<span class="planned-tag">Planned</span>` in the same places. Remove the tag when the feature runs on a unit.

## README and page shape

A README opens the way successful firmware projects do:

1. One sentence: what it is, for which device, and the benefit. No slogans and no claims about other products.
2. A short "why use it" list. Each point is a fact with a number or a name.
3. A table of what you get, one row per area, each row linking to its page.
4. A screenshot near the top and one per major feature. Use an image, never a text note, even before the real capture exists.
5. A quick start in a few lines, close to the top, then a link to the full steps.
6. Docs, contributing, license and an independence note at the bottom.

## Spoken replies come from variant pools (owner rule, 2026-11-25)

The robot never says one fixed canned string twice in a row. Every canned reply kind (dance start, look left, okay ...) has 4 to 8 short variants in `bot-host/maipai_bot_host/reply_variants.py` (`POOLS`). Code calls `pick("kind")`, which chooses at random but never repeats the previous line for that kind; `seed(n)` makes picks repeatable in tests.

- Each line is under 8 words, plain, friendly, no em dash, no exclamation marks.
- Add a variant: append a line to the kind's tuple. Add a kind: add a key with at least 4 lines, then call `pick` where the reply is built.
- Do not add speech where a reply had none (nod, shake and center stay silent). Safety and error lines that carry an instruction stay fixed.
- The lines go through the normal text-to-speech path; no clip cache is keyed by them.
- `host/tests/test_reply_variants.py` fails when a kind has fewer than 4 variants, a line is too long, or a kind repeats back to back.

## Every spoken sound is the character's own voice (owner rule, 2026-11-25)

The robot never speaks in a second voice. Each pre-recorded speech clip (the unit's offline phrases in `host/maipai_body/bodies/stackchan/firmware/assets/phrases`, the host fallback lines in `~/stackchan-models/fallback-lines`) is rendered in the live voice: the local speech server, named once in `commons/bot-host/src/maipai_bot_host/speech/clip_voice.json` (id, model, speaker, speed).

- Change the voice: edit `clip_voice.json`, then run `bash scripts/render-voice-clips.sh` with the speech server up. It regenerates every clip and writes the voice id and a text hash for each into the manifests (`phrases.json`, `fallback-lines/manifest.json`).
- `scripts/voice-clips-check.py` (run by `check.sh`) fails when a clip's manifest voice id differs from `clip_voice.json`, or its text or file no longer matches the manifest.
- Firmware clips reach the robot at the next flash. Tones and earcons (`assets/sounds`) are synthesized bells, not speech.
- A new kind of speech clip goes through this script and its manifest, never a second generator or voice.

# Voices: Piper, Kokoro and Kitten

Placement: host speech (`commons/bot-host/src/maipai_bot_host/speech/kokoro_tts.py` beside `PiperTts` in `sherpa_engines.py`), catalog (`commons/bot-host/src/maipai_bot_host/brain_setup/catalog.py`), the Voice page. Body half, no firmware. Verdict: REBUILD, measured. Status 2026-12-08: engine, catalog, installer and measurements are in; the Voice page lists and downloads Piper voices (second part of this page); the Kokoro and Kitten controls and the tier default are not.

Owner, 2026-12-08: the bundled Piper LJSpeech voice sounds robotic. Two optional sherpa-onnx voices were added and measured. Chatterbox Nano was rejected (3 GB, PyTorch, voice cloning only, archived upstream).

## What is in

- `KokoroTts` and `KittenTts` (`speech/kokoro_tts.py`): same shape as `PiperTts`. `synthesize(text)` yields one segment per sentence, `voice_ids`, `select_voice`, `select_default`. One engine instance is built once and stays loaded; a sentence never reloads it. The model runs on 4 threads by default.
- Speed and pitch: the engine always asks sherpa-onnx for speed 1.0. The per-robot speed and pitch are applied afterwards to the whole sentence for every engine (`speech/pitch.py`, called from `bodies/stackchan/turn.py`), so the new voices behave like Piper. Both voices output 24 kHz audio, which is the rate that path expects.
- Selection: `tts_engine = "piper" | "kokoro" | "kitten"` under `[llm]` in `robot.toml` (default `piper`) and `tts_pack_dir` (default: derived beside the Piper voice in the stack folder). The Kokoro and Kitten module and sherpa-onnx are imported only when one is named; a host on Piper never loads them (test `test_nothing_of_the_new_voices_loads_while_piper_is_selected`).
- Missing files: "The Kokoro voice is not installed. Open Settings, Personalize, Voice and press Download." (Kitten likewise). The files are checked before sherpa-onnx loads.
- Voice list: `voice_list.voices_for` returns the engine's fixed list without loading a model, so the picker and the character editor can show it.
- Catalog (`catalog.VOICE_PACKS`): two pinned k2-fsa packages, downloaded and checked 2026-12-08 (size and SHA-256 equal to what the `tts-models` release lists).
- Installer: `add_voice_pack(engine)` downloads, checks, unpacks into `<stack>/tts-<engine>/`, with its own state (`voice_state()`), Stop and removal of the partial file. It never runs by itself and does not touch the stack install state.

| Pack | File | Size | SHA-256 | License | Language | Memory |
|---|---|---|---|---|---|---|
| Kokoro v1.0 int8 (multi-lang, English voices used) | `kokoro-int8-multi-lang-v1_0.tar.bz2` | 132,353,410 | `72c347230107ef8a31098ec4d468a605244beef5f1ed00db97efa13518800653` | Apache-2.0; eSpeak-NG data GPL-3.0-or-later | English (American, British) | 650 MB |
| Kitten nano 0.8 int8 | `kitten-nano-en-v0_8-int8.tar.bz2` | 31,220,690 | `6fa5be852612ce761094ba74ee6123b4fc4acfefa79bf64dc63acae4a83af2fd` | Apache-2.0; eSpeak-NG data GPL-3.0-or-later | English (American) | 350 MB |

Why v1.0 and not `kokoro-int8-multi-lang-v1_1` or `kokoro-int8-en-v0_19`: v1.0 has the voices the owner's note names (Heart, Michael, Emma) and 132 MB; v1.1 is 147 MB and centres on Chinese voices; v0.19 (103 MB) predates Heart. The Chinese lexicon and dictionary in the package stay unused (loaded files: model, voices, tokens, `lexicon-us-en.txt`, `espeak-ng-data`). Unpacked it is about 315 MB on disk.

## Voices

Kokoro (speaker numbers read from the model's own metadata; the id prefix says accent and sex: `af_` American female, `am_` American male, `bf_` British female, `bm_` British male):

| Voice | Id | Speaker |
|---|---|---|
| Heart, American English, female (the default of the list) | `af_heart` | 3 |
| Bella, American English, female | `af_bella` | 2 |
| Sarah, American English, female | `af_sarah` | 9 |
| Michael, American English, male | `am_michael` | 16 |
| Adam, American English, male | `am_adam` | 11 |
| Emma, British English, female | `bf_emma` | 21 |
| Isabella, British English, female | `bf_isabella` | 22 |
| George, British English, male | `bm_george` | 26 |

Kitten shows "Kitten 2" to "Kitten 5", each as a male and a female voice (`expr-voice-2-m`, `expr-voice-2-f`, and so on, speakers 0 to 7). Voice 2 speaks slowly (its model sets a speed prior of 0.8 to 0.9, so the same sentence is 6 s long where the others take about 3.6 s). No taste words such as "warm" are used: nobody has listened to them yet. British voices use the US lexicon of the package; whether `lexicon-gb-en.txt` sounds better for them is not judged.

## Measurements (this Mac, 2026-12-08)

Apple M5 Max, 128 GB, macOS 27.0.1, sherpa-onnx 1.13.8, CPU only, `num_threads=4`, int8 models. Script: `host/scripts/measure_voices.py`, one engine per process. Texts: one sentence ("Hello, I am your little robot, and I am happy to see you.") and three sentences (about 25 words). First audio is the time until the first sentence is synthesized (the reply streams sentence by sentence); medians of 3 warm runs after one cold run; RTF is synthesis seconds per audio second for the whole reply. Memory is the process's peak resident size (about 52 MB of that is the Python process itself).

| Engine and voice | First audio, 1 sentence | First audio, 3 sentences | Whole 3-sentence reply | RTF | Peak memory | Load |
|---|---|---|---|---|---|---|
| Piper LJSpeech (int8) | 0.34 s | 0.19 s | 0.84 s (8.2 s of audio) | 0.10 | 268 MB | 0.64 s |
| Kokoro af_heart | 1.54 s | 0.98 s | 3.75 s (7.1 s) | 0.52 | 631 MB | 0.48 s |
| Kokoro am_michael | 1.78 s | 1.11 s | 4.22 s (7.7 s) | 0.55 | 633 MB | |
| Kokoro bf_emma | 1.55 s | 1.13 s | 4.11 s (7.2 s) | 0.57 | 633 MB | |
| Kitten expr-voice-2-f | 0.84 s | 0.56 s | 1.89 s (12.4 s) | 0.15 | 330 MB | 0.28 s |
| Kitten expr-voice-3-m | 0.51 s | 0.38 s | 1.27 s (9.3 s) | 0.14 | 330 MB | |
| Kitten expr-voice-4-f | 0.57 s | 0.43 s | 1.38 s (9.5 s) | 0.15 | 330 MB | |

All eight Kokoro voices gave a first audio of 1.47 to 1.73 s for the one-sentence line (RTF 0.48 to 0.56). Reading it: Kokoro is real-time at about half speed, so it keeps up once started but the first sentence takes 1.5 s; Kitten is 3 to 5 times faster than Kokoro, still slower to start than Piper. First audio shortens with the sentence: a first clause of one second of speech takes about half a second, which is a lever (split the first sentence at a comma) that was not built.

Intelligibility check: every clip (Piper, 8 Kokoro voices, 3 Kitten voices; one and three sentences) was transcribed with Moonshine base. All read back the right words; the only differences were punctuation and, for one Kitten clip, a lower-case run-on without punctuation. This says the words are clear, not that the voice sounds good. No audio was played.

Clips for the owner to listen to (a temporary folder, because writing under `/Users/jessetorres/scratch/maipai-weights/kokoro/` was not allowed in the session that made them; copy them there or listen in place; they do not survive a reboot):

- `/var/folders/3q/02d5dgjd3l3b64tpr6vcp2_r0000gn/T/opencode/kokoro/clips/` (Piper, Kokoro Heart, Michael, Emma, Kitten 2 f, 3 m, 4 f)
- `/var/folders/3q/02d5dgjd3l3b64tpr6vcp2_r0000gn/T/opencode/kokoro/clips-all/` (all eight Kokoro voices)

## Default for new installs

Rule: the Medium and Large tiers would bundle Kokoro only if first audio for a one-sentence reply on this Mac was at most 0.6 s. It was 1.5 to 1.8 s for Kokoro. Kitten took 0.51 to 0.84 s (two of the three voices measured were under 0.6 s), but the rule names Kokoro and Kitten is the small fallback, so it is not bundled either. Decision: Piper stays the bundled voice in every tier, tier cards and `catalog.plan` are unchanged, and no existing install changes voice. A test pins this.

## One character voice

The pre-rendered phrase clips (`bodies/stackchan/firmware/assets/phrases`, `speech/clip_voice.json`, `scripts/render-voice-clips.sh`, the voice-id gate in `check.sh`) are unchanged. Short built-in phrases such as the connection messages therefore keep the original voice until the robot is updated. `docs/user/voice.md` says so. The Voice page carries the same note in one line.

## Not verified

- No human has listened to any clip. "Natural" rests on the benchmark in the research brief (UTMOS 4.44 for Kokoro), not on a listening test here.
- Only Apple silicon CPU at 4 threads was measured. The CM4 or an x86 Mac will be slower; GPU and Core ML providers were not tried.
- The speaker numbers of the eight Kokoro voices come from the model metadata and are fixed in `KOKORO_VOICES`; a new package version needs them checked again.
- The installer download ran only against a fake downloader in tests; the real archives were downloaded and unpacked by hand, and the engines were run from the unpacked folders.

## Left to do

1. Voice page, Kokoro and Kitten half: the Voice page now lists, plays and downloads Piper voices (section below). It shows the Kokoro or Kitten list when `tts_engine` names one, but has no Download button for those packs and no Voice engine choice that writes `tts_engine` and `tts_pack_dir` (`modes.set_values`); that needs a route over `Installer.add_voice_pack`, `voice_state` and `voice_pack_overview`. Until it exists the error message's "press Download" has no button for them.
2. Translations for the Kokoro and Kitten controls when they exist (the Piper picker's sentences are translated in all 13 languages).
3. A short first chunk for Kokoro (split the first sentence at a comma) to bring first audio under 1 s, then re-measure for the tier default.
4. Optionally the GB lexicon for the British voices.

---

## Voice picker: Piper voices, the test sentence and downloads (worker voice-picker-2)

Placement: host dashboard (Personalize > Voice) plus host speech. Body half, no firmware. Verdict: REBUILD in steps on top of commit addc6a09 (the built-in speech lists every Piper package in a voices folder and switches without a restart); nothing there was written twice.
User page: [Pick and test the robot's voice](../user/voices.md).

### What it does

- `GET /api/stackchan/voices` (local administrator only) returns the rows of the Voice page: installed voices and the pinned downloads that are not installed. `voice_picker.py` builds it from `speech/piper_voices.py` (the scan of the voices folder) and `maipai_bot_host/brain_setup/catalog.py` (`VOICES`). With a speech server (`tts_url`) the rows are the server's own list and nothing can be downloaded.
- `POST /api/stackchan/voices/download {id}` and `.../voices/stop` run `maipai_bot_host/brain_setup/voice_install.py`: download with the installer's own downloader, check size and SHA-256, unpack only the voice's own files, put the model in place last. The state (`downloading`, `unpacking`, `ready`, `failed`, `stopped` and a percent) is polled by the page with the same progress bar as the AI page. Nothing downloads without this call.
- `POST /api/stackchan/voice/test {voice?, text?, unit?}` says one sentence on the robot. The sentence comes from the `voice_test` pool in `reply_variants.py` (five lines) unless a text of at most 120 characters is given. One test per 3 seconds. The robot speaks it through `speak_reaction`, the same path as any short spoken line, with the chosen voice for that one line (`playback._voice_override`) and the unit's own speed and pitch. Refused with a plain message while the robot talks (`busy`), is muted or in full quiet (`muted`), or is not connected (`not_connected`). In the last case the answer also carries a WAV of at most 5 seconds (`preview.wav_b64`, made by `voice_sample_wav` with the same speed and pitch) that the page plays in an audio element.
- Picking a voice saves the per-unit `speech_voice` pref that was already there. The default voice is saved as an empty value. `PiperTts` looks at the voices folder again when its modified time changes, so a voice downloaded after the host started is offered on the next reply. `synthesize_voice` speaks with one package without touching the voice replies use, so a browser preview cannot change a reply that is being made.

### The Piper voice catalog

Nothing is bundled. Each entry pins the sherpa-onnx package of a [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices) medium voice, int8 (the same kind as the default voice, about 21 MB), from the k2-fsa `tts-models` release. sherpa-onnx cannot load the raw Piper files from Hugging Face without the tokens file and model metadata, so the converted package is the file that works; the SHA-256 values were computed on the downloaded files and match the digests GitHub lists for the release assets (checked 2026-12-08).

| Voice id | Accent, voice | Archive bytes | License (from the voice's MODEL_CARD) |
| --- | --- | --- | --- |
| `en_US-joe-medium` | American English, male | 21,230,019 | CC0 1.0 |
| `en_US-kristin-medium` | American English, female | 20,882,061 | Public domain |
| `en_US-norman-medium` | American English, male | 20,987,233 | Public domain |
| `en_GB-alba-medium` | British English, female | 21,104,326 | CC BY 4.0 |
| `en_GB-northern_english_male-medium` | British English, male | 21,100,291 | CC BY-SA 4.0 |

Credits for the voices that ask for them: Alba, University of Edinburgh (datashare.ed.ac.uk, CC BY 4.0); Northern English male, OpenSLR 83 (CC BY-SA 4.0). The voice's own `MODEL_CARD` is kept beside the model as `<voice>.MODEL_CARD`.

The default stays LJ Speech (`en_US-ljspeech-medium`, public domain), installed with MaiPai Mini AI. Hashes are in `catalog.VOICES`; the download is refused when size or hash differs.

#### Voices left out, and why

- Lessac: the model card points to the Blizzard 2013 research license, which needs a signed agreement per user.
- Ryan and the Hi-Fi Captain voices: CC BY-NC-SA 4.0 (non-commercial). Household use would be allowed, but a pointer from a product that may be sold is easier to defend without them.
- Alan: "All rights reserved", not licensed for commercial use.
- Amy and Jenny: the card says "See URL" and the dataset license was not confirmed.
- Cori: the pinned package's own card says public domain (LibriVox) while the current upstream card says CC BY 4.0 (Hi-Fi TTS). Left out until the two agree.

A new voice is a deliberate change in `catalog.py` with its test (`tests/test_voice_catalog.py` checks the hash length, size, license, address and that two US voices and one UK voice exist).

### The one-character-voice rule on the page

The pre-rendered offline phrase clips (`speech/clip_voice.json`, `scripts/render-voice-clips.sh`, the voice-id gate in `check.sh`) are not touched. A runtime pick changes spoken replies only. The Voice page says so in one line and `docs/user/voices.md` repeats it.

### Not verified (Piper picker)

- No listening test. The new voices were never played here (no audible output was allowed), so how they sound, and whether they suit the face, is unchecked.
- The packages were hashed and their contents listed (model, model JSON, tokens, model card, eSpeak data) but never loaded into sherpa-onnx on this host. The load path is covered with a fake synthesizer only.
- The real download from github.com was not run through the page; tests use a fake downloader and a package built in the test.
- The robot path (`speak_reaction` with a voice override) is covered by unit tests of the route and the bridge methods, not by a robot.
- Only English voices are listed. The page text is translated in all shipped languages, the voices are not.

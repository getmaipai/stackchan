# Local speech model comparison

Measured on the Mac Studio on 2026-12-07 with sherpa-onnx 1.13.8 and 2 decode threads. `scripts/stt-compare.py` generated each reference sentence with macOS `say` in Samantha and Daniel, converted each file to 16 kHz mono PCM, then decoded the same 24 files with the pinned tiny model and Moonshine base int8. WER lowercases and removes punctuation, then computes word edit distance divided by reference words. Decode time excludes model loading. Each model ran in its own process; peak memory is that process's `ru_maxrss`.

Base archive: [sherpa-onnx-moonshine-base-en-int8.tar.bz2](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-moonshine-base-en-int8.tar.bz2), 250,807,309 bytes, SHA-256 `21870cecaa2e44e4e2bf63e02d1072bed183ccd10284871353bd9d24dad14e5e`. Tiny archive: 107,600,538 bytes, SHA-256 `d5fe6ec4334fef36255b2a4010412cad4c007e33103fec62fb5d17cad88086f2`.

| Model | Mean WER | Mean decode | Slowest decode | Peak memory |
|---|---:|---:|---:|---:|
| Moonshine tiny int8 | 12.3% | 0.019 s | 0.038 s | 264.6 MiB |
| Moonshine base int8 | 9.5% | 0.031 s | 0.046 s | 496.0 MiB |

The base reduced mean WER by 22.8% relative to tiny. It corrected Samantha's Dune and Avatar names and tic-tac-toe, but Daniel's Dune question still heard “June.” Both models decoded far below the 0.6-second limit for a 3-second utterance. The base archive is 143.2 MB larger and peak memory is 231.4 MiB higher.

## Utterance results

Each cell gives transcript, WER, and decode time in seconds.

| Voice | Reference | Tiny int8 | Base int8 |
|---|---|---|---|
| Samantha | When is the new Dune movie coming out? | When is the new-doon movie coming out?; 12.5%; 0.038 | When is the new dune movie coming out?; 0%; 0.036 |
| Samantha | What did you think I said? | What did you think I said?; 0%; 0.019 | What did you think I said?; 0%; 0.025 |
| Samantha | Who is the president? | Who is the president?; 0%; 0.014 | Who is the president?; 0%; 0.019 |
| Samantha | What's the weather in Paris? | What's the weather in Paris?; 0%; 0.020 | What's the weather in Paris?; 0%; 0.029 |
| Samantha | Play tic tac toe. | Play TikTok tow; 75%; 0.017 | Play tic tac toe; 0%; 0.028 |
| Samantha | Set a timer for ten minutes. | Set a timer for ten minutes.; 0%; 0.017 | Set a timer for 10 minutes; 16.7%; 0.037 |
| Samantha | How tall is the Eiffel Tower? | How tall is the Eiffel Tower?; 0%; 0.019 | How tall is the Eiffel Tower?; 0%; 0.038 |
| Samantha | Tell me about Spider-Man. | Tell me about Spider-Man.; 0%; 0.020 | Tell me about Spider-Man.; 0%; 0.038 |
| Samantha | When does the new Avatar movie come out? | When does the new avid our movie come out?; 25%; 0.024 | When does the new avatar movie come out?; 0%; 0.043 |
| Samantha | I'm making cherry slushies. | I'm making cherry slushies.; 0%; 0.024 | I'm making cherry slushies.; 0%; 0.042 |
| Samantha | My wife likes strawberries. | My wife likes strawberries.; 0%; 0.021 | My wife likes strawberries.; 0%; 0.038 |
| Samantha | Stop. | Stop.; 0%; 0.008 | Stop; 0%; 0.011 |
| Daniel | When is the new Dune movie coming out? | When is the new June movie coming out?; 12.5%; 0.027 | When is the new June movie coming out?; 12.5%; 0.046 |
| Daniel | What did you think I said? | What did you think I said?; 0%; 0.018 | What did you think I said?; 0%; 0.030 |
| Daniel | Who is the president? | Who is the president?; 0%; 0.013 | Who is the president?; 0%; 0.021 |
| Daniel | What's the weather in Paris? | What's the weather in Paris?; 0%; 0.018 | What's the weather in Paris?; 0%; 0.030 |
| Daniel | Play tic tac toe. | [empty transcript]; 100%; 0.006 | Platic tac toe; 50%; 0.023 |
| Daniel | Set a timer for ten minutes. | Set a time of full ten minutes.; 50%; 0.020 | Set a time of full ten minutes.; 50%; 0.032 |
| Daniel | How tall is the Eiffel Tower? | How tall is the Eiffel Tower?; 0%; 0.020 | How tall is the Eiffel Tower?; 0%; 0.035 |
| Daniel | Tell me about Spider-Man. | Tell me about Spider-Man.; 0%; 0.017 | Tell me about Spider-Man.; 0%; 0.031 |
| Daniel | When does the new Avatar movie come out? | When does the new Avatar movie come out?; 0%; 0.025 | When does the new avatar movie come out?; 0%; 0.040 |
| Daniel | I'm making cherry slushies. | I'm making cherry slushes.; 20%; 0.027 | I'm making cherry slushies.; 0%; 0.036 |
| Daniel | My wife likes strawberries. | My wife likes strawberries.; 0%; 0.024 | My wife likes strawberries.; 0%; 0.030 |
| Daniel | Stop. | Stop.; 0%; 0.008 | Stalk.; 100%; 0.014 |

**Verdict: base is the default (owner decision 2026-12-07).** The measured name and tic-tac-toe improvements justify the 250 MB download and about 500 MB peak memory on a Mac. New installs use Moonshine base int8. Existing tiny installs keep their model until the person chooses **Better hearing: download 250 MB** on the AI page. That action installs base alongside tiny, checks the pinned archive size and SHA-256, updates the configured path, and switches the live engine on its next turn. Tiny remains available on disk; there is no automatic download or removal.

The base archive contains `preprocess.onnx`, `encode.int8.onnx`, `uncached_decode.int8.onnx`, `cached_decode.int8.onnx` and `tokens.txt` in `sherpa-onnx-moonshine-base-en-int8/`. Verified from the archive on 2026-12-07.

The tiny pre-roll silence workaround remains in `commons/bot-host/src/maipai_bot_host/speech/process.py`. On the base model, the publisher's `test_wavs/0.wav` decoded to the same transcript with and without 300 ms of leading silence. Keep the workaround; this single packaged clip does not exercise live microphone pre-roll or the robot's audio path.

Tested: the focused setup, engine and speech backend tests passed (37 passed); catalog pins and default; installed-folder selection; tiny fallback; upgrade download and installer path selection; preservation of existing tiny files; refusal to start a second full install when an install already exists; the base archive SHA-256 and contents; and the 300 ms leading-silence clip check. `bash scripts/verify.sh host` reached tests and reported 307 passed, 1 skipped and 3 failed: `test_ai_section.py::test_the_words_check_reads_six_pages_and_passes` and `test_settings_p_words.py` hit the known dashboard word budget issue, and `test_vad_floor.py::test_floor_ignores_loud_blocks_and_decays` expects 0.03 while the code returns 0.02. Lint and typecheck passed. The final `bash scripts/check.sh` returned exit code 1 after 239 seconds. Its short status line did not identify the failing check.

Not tested: real microphone or robot audio, CM4 latency/memory, an AI-page browser screenshot, or a real-glass/live-host run. No live host data or `hostdata` was touched. The Mac clip comparison above uses synthesized speech and is not a household accuracy study.

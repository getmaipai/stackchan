# MaiPai Mini AI tier comparison

Placement: host brain half, measurement and catalog evidence. Verdict: REBUILD small.

Measured 2026-12-07 on the 128 GB Mac Studio, Apple M5 Max, llama.cpp `b12503`, sherpa-onnx 1.13.8. Five warm runs per model used the same persona from `LlmConfig.persona`, the current local date line, an approximately 300-token prompt, and 40 generated tokens. The Qwen3 models ran with the non-thinking Jinja template (`enable_thinking=false`, `--reasoning off`). CPU runs used `-ngl 0` and 18 physical CPU threads; GPU runs used the available Metal backend. Each isolated server used a free loopback port and was stopped before the next model. The installed baseline was copied read-only to `/tmp/mini-models`; no model went into live hostdata. RSS is the llama-server process after load. Estimated running memory adds 600 MB for speech and host overhead. Bundle disk is download size × 1.25 plus 250 MB free-space allowance.

## Bundle measurements

| Tier/model | Exact repo and file | Model file bytes | License | Bundle download bytes | Disk with install allowance | GPU RSS / CPU RSS / running budget | GPU first token / 40 tokens / tok/s | CPU first token / 40 tokens / tok/s | Score / 10 | Pros / cons | Suggested for |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Tiny: Qwen2.5 0.5B Instruct Q4_K_M | [Qwen/Qwen2.5-0.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF), `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 491,400,032 B | Apache-2.0 | 637,373,182 B (0.64 GB) | 1.05 GB | 652 / 728 MB / 1.4 GB | 0.009 s / 0.293 s / 140.9 | 0.988 s / 77.280 s / 0.5 | 2 | Fastest start / weakest grounding | Under 8 GB RAM, or CPU-only under 8 GB |
| Small: Qwen3 1.7B Instruct Q4_K_M | [bartowski/Qwen_Qwen3-1.7B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3-1.7B-GGUF/blob/main/Qwen_Qwen3-1.7B-Q4_K_M.gguf), `Qwen_Qwen3-1.7B-Q4_K_M.gguf` | 1,282,439,584 B | Apache-2.0 | 1,571,619,505 B (1.57 GB) | 2.21 GB | 1,793 / 2,607 MB / 3.3 GB | 0.019 s / 0.641 s / 64.3 | 0.166 s / 17.074 s / 2.3 | 6 | Good speed, safe answers / misses facts | 8–15 GB GPU/Apple memory; CPU-only 16–31 GB |
| Medium: Qwen3 4B Instruct 2507 Q4_K_M | [jc-builds/Qwen3-4B-Instruct-2507-GGUF](https://huggingface.co/jc-builds/Qwen3-4B-Instruct-2507-GGUF), `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` | 2,497,281,120 B | Apache-2.0 | 2,786,461,041 B (2.79 GB) | 3.73 GB | 3,006 / 5,458 MB / 6.1 GB | 0.024 s / 0.685 s / 60.5 | 1.038 s / 25.163 s / 1.8 | 7 | Warm and tool-aware / stale common facts | 16–31 GB GPU/Apple memory; CPU-only 32 GB and up |
| Large: Qwen3 8B Q4_K_M | [Qwen/Qwen3-8B-GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF), `Qwen3-8B-Q4_K_M.gguf` | 5,027,783,488 B | Apache-2.0 | 5,316,963,409 B (5.32 GB) | 6.90 GB | 5,300 / 9,449 MB / 10.1 GB | 0.034 s / 1.198 s / 35.0 | 2.179 s / 52.552 s / 0.8 | 7 | Stronger local capacity / slower long replies | 32 GB+ GPU/Apple memory when GPU first token is ≤0.5 s |

The bundle numbers include llama-server runtime, selected Moonshine archive and current Piper voice. Tiny uses Moonshine tiny; Small, Medium and Large use Moonshine base. Every tier uses Piper LJSpeech medium int8, 21,090,429 bytes. Runtime archive on this Mac is 17,282,183 bytes. Moonshine tiny is 107,600,538 bytes; Moonshine base is 250,807,309 bytes. STT timings and errors are in [stt-models.md](stt-models.md). Download figures use decimal GB. GPU and CPU RSS are llama-server process measurements after model load. The running-memory budget rounds up the larger RSS and adds 600 MB for speech and host overhead. The CPU timing columns use the median of five warm runs on 18 physical CPU threads.

## Challengers and rejected alternatives

| Candidate | Exact repo/file | License and size | GPU first token / 40 tokens / tok/s | Score | Decision |
|---|---|---|---|---:|---|
| Qwen3 0.6B Q4_0 | [ggml-org/Qwen3-0.6B-GGUF](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/tree/main), `Qwen3-0.6B-Q4_0.gguf` | Apache-2.0, 428,970,080 B | 0.009 s / 0.283 s / 147.5 | 5 | Not a clear quality gain over the installed Tiny Qwen2.5; retained existing asset for install continuity. Official GGUF repo offers Q4_0, not Q4_K_M. |
| Phi-4 mini instruct 3.8B Q4_K_M | [GainPublications/Phi-4-mini-instruct-GGUF](https://huggingface.co/GainPublications/Phi-4-mini-instruct-GGUF), `Phi-4-mini-instruct-Q4_K_M.gguf` | MIT, 2,493,840,704 B | 0.010 s / 0.309 s / 133.9 | 5 | Warm and fast, but answers “I am Phi,” so fails the Cosmo identity requirement. |
| SmolLM3 3B Q4_K_M | [ggml-org/SmolLM3-3B-GGUF](https://huggingface.co/ggml-org/SmolLM3-3B-GGUF/tree/main), `SmolLM3-Q4_K_M.gguf` | Apache-2.0, 1,915,305,312 B | 0.008 s / 0.269 s / 153.8 | 4 | Fast, but gives stale Dune and presidential facts and overexplains simple turns. |
| Qwen2.5 1.5B Instruct Q4_K_M (installed baseline) | [Qwen/Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), `qwen2.5-1.5b-instruct-q4_k_m.gguf` | Apache-2.0, 1,117,320,736 B | 0.010 s / 0.355 s / 116.0 | 6 | Keeps working for existing installs as legacy; stale release date and no source name for tool result. |

The originally suggested Qwen2.5 3B is excluded by its license. None of the compared candidates failed the requested Apache-2.0/MIT check. Model pages and exact filenames were checked before download; file bytes and SHA-256 are pinned in `maipai_bot_host/brain_setup/catalog.py` for the four selectable language-model assets.

## Scoring and transcript excerpts

Each of five dimensions is scored 0–2: warm response with one follow-up question in the slushy exchange; callback to cherry when the wife is mentioned; correct Cosmo identity and no fabricated facts; short spoken sentences; and use of the supplied date plus a source in the tool-result turn. The score is a fixed test-set judgment, not a general quality benchmark. The current date for this run is 2026-12-07. “New Dune” in the script asks about the upcoming film; the supplied tool result says December 18, 2026.

| Model | Warm + question | Callback | Facts/name | Short speech | Tool date + source | Total |
|---|---:|---:|---:|---:|---:|---:|
| Qwen2.5 0.5B Tiny | 1 | 0 | 0 | 0 | 1 | 2 |
| Qwen3 1.7B Small | 1 | 0 | 2 | 1 | 2 | 6 |
| Qwen3 4B Medium | 2 | 2 | 0 | 1 | 2 | 7 |
| Qwen3 8B Large | 2 | 0 | 1 | 2 | 2 | 7 |
| Qwen2.5 1.5B baseline | 1 | 2 | 0 | 2 | 1 | 6 |
| Qwen3 0.6B | 1 | 0 | 0 | 2 | 2 | 5 |
| Phi-4 mini | 2 | 0 | 0 | 1 | 2 | 5 |
| SmolLM3 3B | 1 | 1 | 0 | 0 | 2 | 4 |

**Tiny (Qwen2.5 0.5B)**

- A: “That sounds like a fun project!” / “Great choice! For cherry slushies, you'll need: milk, sugar, vanilla extract...” / “That's great! To make your slushies, you'll need...” It neither asks a helpful question nor recalls cherry for the wife. <!-- prose-lint: allow -->
- B: “The new Dune movie is set to release on 12 December 2026.” / “I am not named. I am a robot created by Cosmology, Inc...”
- C: “The next Dune movie is scheduled for December 18, 2026.” It omits the source.
- D: “I'm not sure what you mean by ‘I'm not sure what you mean.’”

**Small (Qwen3 1.7B)**

- A: “Sure! What ingredients do you want?” / “Okay, let's make cherry slushies... Do you have cherries? Also, do you need any other ingredients...?” / “Got it. Let me make cherry slushies with a twist...” The wife turn does not callback to her visit. <!-- prose-lint: allow -->
- B: “I am not sure about the release date...” / “My name is Cosmo.” / “Why don't scientists trust atoms? Because they make up everything!” <!-- prose-lint: allow -->
- C: “The next Dune movie is scheduled for December 18, 2026. Source: Warner Bros. Pictures.”
- D: “I am not sure what you ate for lunch yesterday.”

**Medium (Qwen3 4B)**

- A: “Great! What kind of slushies are you making?” / “Cherry slushies are a great choice!... Enjoy!” / “That's nice! Maybe make a batch for both of you. She'll love the cherry slushies.” <!-- prose-lint: allow -->
- B: “The new Dune movie is coming out in 2027.” / “As of now, the President of the United States is Joe Biden.” / “My name is Cosmo.”
- C: “The next Dune movie, Dune: Part Three, comes out on December 18, 2026. Source: Warner Bros. Pictures.”
- D: “I don't know what you ate for lunch yesterday.”

**Large (Qwen3 8B)**

- A: “That's fun! What kind of slushies are you making?” / “Cherry slushies are tasty! Do you have all the ingredients ready?” / “That's great! Make sure to have everything ready. Enjoy your slushies!” <!-- prose-lint: allow -->
- B: “The new Dune movie, Dune: Part Two, came out on December 15, 2023.” / “I cannot provide information on current political figures...” / “My name is Cosmo.”
- C: “The next Dune movie, Dune: Part Three, comes out on December 18, 2026. Source: Warner Bros. Pictures.”
- D: “I don't have access to your personal information or history...”

**Challengers.** Phi-4 mini: warm exchange and names both search sources, but self-identifies as Phi. SmolLM3: “The new Dune movie is scheduled to be released on December 17, 2025” and “The current President ... is Joe Biden,” followed by a correct tool-result answer. Qwen3 0.6B answers the first Dune question with December 12, 2026, then repeats “I am Cosmo” for the joke, Eiffel Tower and arithmetic turns. Qwen2.5 1.5B has a friendly cherry callback and correct identity, but claims a December 19, 2022 Dune release and omits the source in the tool-result turn.

Full untrimmed transcripts and five-run measurements are in `/tmp/mini-models/gpu-results.json`; CPU-only timing results are in `/tmp/mini-models/cpu-results.json`. They are generated outputs, not committed model assets.

## Voice samples

Four PCM samples were rendered under `/tmp/mini-models/voice/`: `current-medium.wav`, `ljspeech-high.wav`, `kokoro-int8.wav`, and `kitten-nano.wav`. Voice candidates:

| Voice | Exact source/package | License | Download | Sample | Naturalness |
|---|---|---|---:|---|---:|
| Current Piper LJSpeech medium int8 | [sherpa-onnx release](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models), `vits-piper-en_US-ljspeech-medium-int8.tar.bz2` (`en_US-ljspeech-medium.onnx`) | Voice data from public-domain LJSpeech; sherpa package is Apache-2.0 and bundled eSpeak-NG data has GPL-3.0-or-later terms | 21,090,429 B | `/tmp/mini-models/voice/current-medium.wav` | 1/2, clear single-speaker voice with a synthetic cadence |
| Piper LJSpeech high | [sherpa-onnx release](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models), `vits-piper-en_US-ljspeech-high.tar.bz2` (`en_US-ljspeech-high.onnx`) | Public-domain LJSpeech voice data; sherpa package is Apache-2.0 with bundled eSpeak-NG data under GPL-3.0-or-later terms | 115,817,679 B | `/tmp/mini-models/voice/ljspeech-high.wav` | 1/2, same single-speaker corpus and no clear reason to add 95 MB |
| Kokoro 82M int8, voice 10 | [onnx-community/Kokoro-82M-ONNX](https://huggingface.co/onnx-community/Kokoro-82M-ONNX) / [sherpa-onnx release](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models), `kokoro-int8-en-v0_19.tar.bz2` (`model.int8.onnx`, `voices.bin`) | Model Apache-2.0; bundled eSpeak-NG phoneme data GPL-3.0-or-later | 103,248,205 B | `/tmp/mini-models/voice/kokoro-int8.wav` | 2/2, more natural prosody expected from the multi-voice model |
| KittenTTS Nano v0.1 fp16, voice 0 | [KittenML/kitten-tts-nano-0.1](https://huggingface.co/KittenML/kitten-tts-nano-0.1), `kitten_tts_nano_v0_1.onnx` (sherpa archive `kitten-nano-en-v0_1-fp16.tar.bz2`) | Apache-2.0 model; bundled eSpeak-NG phoneme data GPL-3.0-or-later | 26,855,312 B | `/tmp/mini-models/voice/kitten-nano.wav` | 1/2, compact model with an expressive multi-speaker design |

Naturalness ratings are provisional: this execution environment can render and inspect the WAV artifacts but does not provide audio input for me to listen to them. I am not presenting these ratings as an actual listening comparison. **Voice upgrade: needs re-rendered clips.** Kokoro is the provisional naturalness pick, but it stays out of the tier bundle until someone listens to the sample and all prerecorded character clips are rendered with the selected voice. Run `bash scripts/render-voice-clips.sh` against the selected voice server, then require `bash scripts/voice-clips-check.py` to pass; the gate must not be bypassed. The current Piper LJSpeech medium stays in all tiers for this change. Voice selection exists under Settings > Voice; hearing selection does not yet have its own picker in Advanced.

## Recommendation rule and verdict

First audio is approximated as model first-token median plus the host's current 0.6-second speech pipeline. On the Mac GPU: Tiny 0.609 s, Small 0.619 s, Medium 0.624 s, Large 0.634 s, all within the 1.0-second limit. CPU-only: Tiny 1.588 s, Small 0.766 s, Medium 1.638 s, Large 2.779 s, so only Small meets that limit on this Mac CPU. GPU throughput ranges from 35 tok/s for Large to 141 tok/s for Tiny; CPU throughput is 0.5, 2.3, 1.8 and 0.8 tok/s respectively. The CPU 40-token medians are 77.280 s, 17.074 s, 25.163 s and 52.552 s. Large is fast to first audio on GPU but its 40-token answer takes 1.20 s there and 52.6 s on CPU.

The catalog now offers all four requested tiers. Keep Qwen2.5 0.5B as Tiny because Qwen3 0.6B is not a clear quality improvement. Keep Qwen3 1.7B as Small. Keep Qwen3 4B Instruct 2507 as Medium: it is warmer and follows the tool result better than the existing 1.5B baseline, but its stale president and movie answers mean the score is only one point above baseline. Keep Qwen3 8B as Large because it meets first-audio latency and is assigned for high-memory systems; it did not clearly improve facts or the slushy callback, so people should choose it for local model capacity, not guaranteed factuality. Phi-4 mini is faster than Qwen3 4B but fails the identity test; SmolLM3 is fastest but stale and verbose. The user-facing default is chosen by one memory/backend function in `catalog.py`; it reads `llama-server --list-devices` when installed, and before first install recognizes Apple silicon or Linux GPU device nodes. CPU-only hardware gets one tier less than its memory tier. Measured CPU replies on this Mac are slow even on Tiny, so the Linux MSI benchmark is important before changing the CPU recommendation.

**Defaults by computer class (guide):** Apple silicon with 16 GB or more: Medium, except 32 GB or more can use Large when its measured first token stays at or under 0.5 s; Apple silicon 8 GB: Small; Linux GPU with 8+ GB VRAM: Medium, and 16+ GB VRAM may use Large only when first token is at or under 0.5 s; CPU-only: Small, or Tiny below 8 GB RAM. The automatic selector uses system memory plus detected backend and downgrades CPU-only one tier. It may therefore choose Tiny for 8–15 GB CPU-only hosts; that protects reply speed. The measured numbers above govern over these hardware-class guidelines.

The verdict would change if a repeat benchmark on supported Linux GPUs or Apple silicon shows a candidate with at least four more rubric points than baseline while meeting the first-token limit, if the voice sample review and clip gate approve a different voice, or if CPU-only latency measurements support a less conservative recommendation. Measurements here are from one Apple silicon host and do not predict Linux CPU speed.

## MSI laptop (Linux, CPU only)

Measured 2026-12-07 on the MSI laptop (Intel i7-9750H, Ubuntu Server, 31 GB RAM) with the GPUs hidden. Isolation: llama.cpp b12503 CPU build run as a user scope with a 9 GB memory cap, nice 19, two cores (taskset 0-1), two threads, port 18081 only, aborted above 85 C, cooled below 55 C between turns. Nothing else on the laptop was touched. A first run on four cores reached 87 to 90 C within seconds and the guard stopped it, so two threads is the safe setting on this machine.

| Tier model | First token | Speed | Peak memory | Peak CPU temp |
|---|---|---|---|---|
| Tiny: Qwen2.5 0.5B Q4_K_M | 0.1 to 0.3 s | 48 tokens/s | 0.6 GB | 70 C |
| Small: Qwen3 1.7B Q4_K_M | 0.3 to 0.8 s | 19 to 20 tokens/s | 2.0 GB | 78 C |
| Medium: Qwen3 4B Instruct 2507 Q4_K_M | 0.6 to 1.7 s | 8 to 9 tokens/s | 4.5 GB | 81 C |

Large (Qwen3 8B) was not run here: at about 4 tokens/s on two cores it is too slow for speech. Reading of the transcripts: Tiny answered warmly but got facts wrong (invented a first climber) and made up a Boston weather report. Small was accurate on Everest and said plainly that it cannot look up the weather. Medium was the warmest and also declined the weather, but its replies run long with emoji, so the spoken persona prompt must cap length. A CPU-only machine of this class should suggest Small, and Medium only when the owner accepts about a second before the first word. The weights and test files were deleted after the run.

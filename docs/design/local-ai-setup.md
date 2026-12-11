# Set up an AI on this computer

Status: built. The AI page and Add robot flow offer four installable local bundles. Nothing downloads until the person presses **Download**.

## What this is

A person with no model server picks MaiPai Mini AI. The host installs a language model, speech-to-text model and text-to-speech voice, runs them on this computer, and points the robot at them. Downloads happen only after a person confirms; the host contacts the listed publishers and package index.

## Current bundles

| Tier | Language model | Hearing | Voice | Bundle download | Memory budget |
|---|---|---|---|---:|---:|
| Tiny | Qwen2.5 0.5B Instruct Q4_K_M | Moonshine tiny English int8 | Piper LJSpeech medium int8 | 637,373,182 B | 1.4 GB |
| Small | Qwen3 1.7B Instruct Q4_K_M | Moonshine base English int8 | Piper LJSpeech medium int8 | 1,571,619,505 B | 3.3 GB |
| Medium | Qwen3 4B Instruct 2507 Q4_K_M | Moonshine base English int8 | Piper LJSpeech medium int8 | 2,786,461,041 B | 6.1 GB |
| Large | Qwen3 8B Q4_K_M | Moonshine base English int8 | Piper LJSpeech medium int8 | 5,316,963,409 B | 10.1 GB |

All four language models are Apache-2.0. The 1.5B Qwen2.5 remains a legacy install and is not offered as a new tier. Each platform runtime remains pinned in `maipai_bot_host/brain_setup/catalog.py`; Mac and Linux CPU builds are supported. Metal/CUDA/Vulkan is used only when `llama-server --list-devices` finds a GPU backend. Otherwise the host runs CPU inference with physical CPU threads. The current Piper download includes public-domain LJSpeech voice data and eSpeak-NG phoneme data under GPL-3.0-or-later; notices are in `THIRD-PARTY.md`.

Download includes the runtime, language model, hearing, and voice archives. Disk estimate adds a 25% unpacking margin and 250 MB. Memory budget combines the measured language-model RSS with speech and host overhead. Exact repos, files, checksums, per-backend timings, transcripts and scoring are in [mini-models.md](mini-models.md).

## Recommendation and picker

One recommendation function uses available system memory and backend. Tiny is suggested below 8 GB or when memory is unknown. With a GPU backend, Small is suggested at 8–15 GB, Medium at 16–31 GB, and Large at 32 GB or more if the measured Mac GPU first-token time remains at or below 0.5 seconds. CPU-only computers get one tier below their memory tier. Before first install the Add robot flow and AI page preselect the suggestion. A selection remains in place when a person changes routes or reopens the picker. An installed tier stays selected until the person picks a replacement.

The dashboard card shows the language model, hearing, voice, one pro, one con, bundle download, running-memory budget and the suggestion tag. **Advanced** links to the independent voice picker; hearing does not yet have a separate picker. Changing bundle reuses the confirm, remove-old, download-new flow. A choice on first install downloads only after the person presses the button.

## Where it lives

Files stay in the host's `local-stack/` data folder, with `installed.json` recording the tier, platform and measured test turn. Existing Qwen2.5 0.5B and 1.5B installations keep their files; old metadata is mapped to a legacy/tiny choice without fetching a replacement. Removing MaiPai Mini AI deletes the folder and its `[llm]` lines in `robot.toml`.

## What the wizard shows

1. Four tier cards, the bundle sizes, available memory and the suggested tier.
2. A progress bar that names the file and source as it downloads. Stop removes partial files.
3. A test turn after install with the measured time to first word; speech stages are measured on the first real turn.
4. The wizard continues to the next setup step with MaiPai Mini AI selected.

## Stop and remove

Stop ends the local server. Remove on the AI page deletes `local-stack/` and its `[llm]` lines. Replacing a tier asks first, removes the previous bundle, and then downloads the selection.

## Privacy

After download, the model server listens only on `127.0.0.1`. The robot talks to this computer. Web search, when enabled, sends recent-fact questions to the configured search provider; it can be disabled on the AI page. The install page names model and runtime publishers before download.

## If this computer is too small

The installer checks free disk and memory before download. It reports the missing amount and suggests another route or tier. Unsupported platforms show why local install is unavailable and offer MaiPai Home or the person's own model. The robot keeps working alone in every case.

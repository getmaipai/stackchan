# Intent router (Smarter understanding)

On the built-in model, a small embedding model (all-MiniLM-L6-v2) now decides which tool a spoken sentence needs: web search, clock, date, math, unit conversion, countdown, plain chat or a robot command. On 154 held-out sentences it picks the right tool 94.8% of the time, against 50.0% for the regexes it replaces, with no false searches on chat or command sentences. It adds about 4 ms per sentence and about 160 MB of memory while it runs. The regexes stay as the fallback on any timeout or error, so a turn is never blocked.

Placement: host brain half, built-in model only. Never the custom LLM, Home or the cloud. Verdict: REBUILD (the regexes are the spec for the fallback and the precise fast paths). Owner decision 2026-12-07: add it by default, whatever the numbers; this page reports them as measured.

## What it does

One sentence goes through four steps, first match wins (`commons/bot-host/src/maipai_bot_host/brain/intent_router.py`, `route_text`):

1. Keyword rule. The words `search`, `google` and `look it/that/this up` (or `look up` followed by something to look up) force a search. A bare "look up" is the head command, not a search.
2. Weather. Never searched, as before (no weather tool exists).
3. Exact regex fast paths. The precise clock, date, ISO countdown, "N percent of M", known-unit conversion and digit arithmetic patterns in `local_tools.fast_path_intent`. The loose "what is ..." math trigger is not a fast path any more; it used to answer "what is your name" with "That did not work."
4. Embedding. The sentence is embedded, compared with the examples in `intent_examples.json`, and the intent with the best score wins when it clears the threshold and the margin. Otherwise the sentence is chat.

After routing, `local_tools` and `tool_slots.py` read the numbers, units and dates with plain regexes and tables. They now also understand number words ("fifteen percent of eighty"), common unit questions ("how many ounces in a pound"), and dates ("how many days until christmas"). A sentence the tool cannot read goes to the chat model, which has the date and time in its prompt, instead of a canned failure. A search that the router chose runs even when the old search patterns would not match (`WebSearch.handle(..., forced=True)`).

Search backstop: when the router says chat, but the old search patterns say the sentence asks for something recent (three words or more), it is searched anyway, only while Web search is on. A command is never searched. This variant is "d" below.

Fallback: any timeout (300 ms), error, a model that is not installed yet, or the switch off returns no route, and the old regexes decide exactly as before. The first turn after a host start uses the regexes while the small model starts in the background (about 3.6 s the first time, 0.2 s with the cached example vectors).

## The model

| Item | Value |
|---|---|
| Model | sentence-transformers/all-MiniLM-L6-v2, 384 dimensions, 256 word pieces |
| File | `all-MiniLM-L6-v2-Q8_0.gguf` from second-state/All-MiniLM-L6-v2-Embedding-GGUF, pinned at repo commit `544f204f2eaa2d71361ffc74d6df7170285b286a` |
| License | Apache-2.0 (model card on both the base and the GGUF repo) |
| Size | 25,008,064 bytes |
| SHA-256 | `263215c3cadd6e16740741a7624ab4cbb6c8e777688bd5331ecfbf5681c2f8ed` |
| Reference file | F16, 45,949,216 bytes, `797b70c4edf85907fe0a49eb85811256f65fa0f7bf52166b147fd16be2be4662` (the same hash leliuga's repo lists) |
| Server | the llama-server already installed (b12503), `--embeddings --pooling mean -c 512 -ub 512 -b 512 --host 127.0.0.1`, a free local port (never 8081), CPU only (`-ngl 0`), started lazily, stopped when the switch goes off or the host exits |

Checks that run on this build:

- The sbert quick-start sentences give 0.668, 0.103 and 0.140 against the published 0.666, 0.105 and 0.141. The GGUF is the right model.
- Vectors come back unit length (norm 1.0000), so cosine is a plain dot product.
- Q8_0 against F16 over all 310 labeled sentences: cosine min 0.99905, mean 0.99983 (limit 0.99). Q4 is not used.
- Start-up self-check: identical sentences at least 0.99, an unrelated pair at most 0.5, no NaN. A failed check retries once with `--flash-attn off`; no NaN appeared on this build, so that path is untested against a real NaN.
- All examples go in one batched call (0.16 to 0.33 s for 177 sentences) and are cached on disk, keyed by the model's SHA-256, the examples file hash and the normalization version (`intent-vectors.json`, about 700 KB, in the stack folder).

## Thresholds

All in one place at the top of `intent_router.py`: threshold 0.30, margin 0.04, short-sentence extra 0.10 (one or two words must clear the threshold by 0.10 more), score = mean of the top 2 similarities per intent.

How they were fitted (`host/scripts/measure_intent_router.py`): a grid over threshold 0.20 to 0.80, margin 0 to 0.15 and short extra 0 to 0.15 on the tune half only. Every setting within one point of the best tune accuracy (99.4%) was acceptable; of those the script takes the one that fires the fewest wrong tools on chat and command sentences (a false search sends a private sentence to the internet), then the highest threshold, margin and extra. Result: 0.30, 0.04, 0.10, tune accuracy 98.7%.

The start of 0.55 from the research notes does not fit this model. MiniLM scores for short spoken sentences sit low: a correct search match scores about 0.45 to 0.47 (mean of two examples), a math match 0.52, and only close paraphrases such as "how many days until christmas" reach 0.8. On the first run (170 examples) at 0.55 and 0.05, router-alone accuracy on the held-out half was 66% and only 7% of searches were found. The explicit chat class (58 examples) does most of the work that a high threshold would do; the threshold only stops weak guesses.

## Measured results

Labeled set: `host/tests/fixtures/intent_utterances.json`, 310 spoken-style English sentences, 156 tune and 154 held-out, split alternately within each label after sorting by hash. Labels: search 59, clock 24, date 22, math 30, convert 26, countdown 22, command 44, chat 83. Examples: 177 sentences (search 31, clock 12, date 12, math 14, convert 17, countdown 13, command 20, chat 58), none copied from the labeled set (a test fails if one is). The counts go past the 8 to 15 guide for the open-ended intents (search 31, chat 58, command 20, convert 17); the narrow ones (clock, date, math, countdown) stay at 12 to 14.

Accuracy on the held-out half only (154 sentences):

| Variant | Accuracy | Tool decision (chat and command merged) | False searches on chat or command | Wrong tools on chat or command |
|---|---|---|---|---|
| a. old regexes | 50.0% (77) | 63.6% | 1 ("look up") | 5 |
| b. router alone | 90.3% (139) | 92.2% | 0 | 1 |
| c. router + keyword rules + fast paths | 93.5% (144) | 95.5% | 0 | 1 |
| d. c + search backstop (shipped) | 94.8% (146) | 96.8% | 0 | 1 |

The regexes have no "command" label, so the strict 8-way column undercounts them; the tool-decision column removes that and still shows a 33 point gap. The tune half agrees in direction: a 52.6%, c 98.7%, d 99.4% (tuned on it, so not evidence).

Recall per label on the held-out half, a then d: search 59% then 90% (17 to 26 of 29), clock 75% then 100%, date 36% then 100%, math 60% then 100%, convert 8% then 100%, countdown 0% then 91%, command 0% then 86% (19 of 22), chat 90% then 98% (40 of 41).

What the old regexes got wrong that the router fixes: "what is your name", "what's up", "what is the biggest animal" and "what is your favorite food" were answered by the math tool with "That did not work."; "how many days until christmas" and every spoken countdown went to the model; spoken conversions ("how many ounces in a pound") and number words were never read.

Remaining errors in the shipped variant on the held-out half: three searches missed ("find me a recipe for banana bread", "what did the president say today" routed to date, "what is the news today"), one countdown ("how many days until the end of the month"), three commands sent to chat ("come here", "look up", "play twenty questions"), one chat sentence sent to convert ("how far is the moon"), one chat sentence sent to search ("I am going to the store", tune half). A missed search or command falls through to the chat model, which is the old behavior.

The eleven failures named in the brief, with the shipped rule: "when is the new dune movie coming out", "who is the president", "when is the new june movie coming out" (search, by embedding), "search the web for the new dune movie" and "I told it to search" (search, by keyword), "what time is it" (clock, by regex), "how are you", "tell me a joke", "I am busy right now" (chat), "what is fifteen percent of eighty" (math) and "how many kilometers in five miles" (convert). All eleven route right.

Latency per sentence (this Mac, Apple M5 Max, 60 sentences, 3 passes, one HTTP call each):

| Where | Embedding call median / p90 | With the decision median / p90 |
|---|---|---|
| Metal (default device) | 2.8 / 3.9 ms | 4.4 / 5.5 ms |
| CPU only (`-ngl 0`, shipped) | 1.8 / 2.1 ms | 3.4 / 3.7 ms |

The decision itself (pure Python dot products over 177 vectors) is about 1.6 ms. The small model is faster on the CPU than on Metal, and the CPU leaves the GPU to the chat model. Memory of the embedding server: 92 to 159 MB resident across runs; the catalog budgets 175 MB.

## Installing it

`catalog.EMBED_MODEL` is a component of every tier (`plan()` and `needs()` include its 25 MB and 175 MB), pinned by size and SHA-256 like the other files, and installs with the rest. The AI page shows the switch "Smarter understanding" (default on) beside "Search the web", for the built-in model only. A stack installed before this change gets no silent download: the switch shows a "Download 25 MB" button that starts the one download. Until the file is there, the regexes answer. `mini_ai_status()` does not exist on main, so nothing was added to an updates status.

## Not verified

- Nothing was measured on a computer without a GPU. "CPU only" here means `-ngl 0` on the M5 Max. Linux and Intel Mac runs were not tried.
- English only. Other languages were not tested; MiniLM-L6 is an English model.
- The labeled set was written by one author, and its halves come from one pool, so near-paraphrases sit on both sides. Real household speech will be messier; treat 94.8% as an upper bound for this kind of sentence. Several classes have only 11 to 22 held-out rows, so one sentence moves a class by 5 to 9 points.
- Moonshine's real output (case, punctuation, slips like "turn of the light") was approximated by hand-written slips, not recorded speech. Sentences are lowercased and stripped of punctuation before embedding; embeddings change with case and a final question mark (the France and Japan capital pair scores 0.20 lowercase and 0.47 with capitals and a question mark).
- Two choices were made after seeing held-out errors: the "look up" refinement of the keyword rule (a bare "look up" was a false search, in the old regex too) and the search backstop. The tune half points the same way, but the held-out numbers for c and d run a little high for that reason. The exemplars were edited using tune-half errors only.
- The backstop keeps the old search patterns' own false positives for sentences of three words or more; none showed on the labeled set.
- "I told it to search" now routes to search, but the query sent is that sentence itself; the router has no memory of the earlier turn.
- The flash-attention NaN fallback, the 300 ms timeout under real load, and the three-failure restart are covered by unit tests with fakes, not by a loaded host.
- The live host, its model on port 8081 and the robot were not touched. Nothing was spoken.
- The "Smarter understanding" help line is 15 words; `tests/test_settings_p_words.py` allows 14. The owner gave the wording, so it is kept, and that test (already failing on main for another line) now lists one more.

## Rerun the measurement

```
cd host
uv run python scripts/measure_intent_router.py --server <llama-server> --model <Q8_0.gguf> --f16 <F16.gguf> --out /tmp/measure.json
```

It starts its own embedding servers on free ports, prints the JSON, and leaves the chat model alone. After any change to the examples or the labeled set, rerun it and copy the tuned values into `intent_router.py`. The skipped-unless-present tests in `host/tests/test_intent_router.py` run the real model when the GGUF is in `MAIPAI_INTENT_MODEL` and a llama-server in `MAIPAI_LLAMA_SERVER`.

## Sources

- llama.cpp embeddings docs (`--embeddings --pooling`) and the b12503 `llama-server --help` on this computer.
- huggingface.co/second-state/All-MiniLM-L6-v2-Embedding-GGUF and huggingface.co/sentence-transformers/all-MiniLM-L6-v2 (license, file list, hashes; fetched 2026-12-07).
- aurelio-labs semantic-router threshold optimization docs (per-route threshold fit, held-out split).

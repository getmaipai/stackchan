# Mini model: bigger speech model and the warm cloud personality (backlog)

Status: the tier comparison and scripted warm-conversation measurement are complete; see [mini-models.md](../design/mini-models.md). Cross-session notes and callbacks remain backlog.

## 1. Bigger speech-to-text model
Measured 2026-12-07: Moonshine tiny (English, int8, 119 MB) hears "when is the new Dune movie coming out" as "the new June movie" or "the new-doon movie". Names and uncommon words are its weak spot, and the language model then answers the wrong question.
- Try Moonshine base (same sherpa-onnx family, same loader), then Whisper small if base still garbles names.
- Test first, change nothing on the robot: run the clips in `.runs/` (Dune, "what did you think I said", five more with names) through each model, report the transcript, seconds to decode and memory.
- Pick by accuracy per second. The catalog entry is `commons/bot-host/src/maipai_bot_host/brain_setup/catalog.py` (`stt`). A bigger model must keep the first-audio target (median 1.0 s) or be offered as a "Better hearing" choice next to the AI size.

## 2. The warm personality, on the mini model
What the owner remembers from the old cloud brain: positive and curious. Told "I'm making slushies" it said it loves them and asked what kind; told "cherry" it said cherry is the best and asked who they would share with; later, when the wife came up, it suggested she might enjoy a slushy.
That is three skills:
1. **Tone**: warm reply, then one short question. A persona prompt plus two or three example turns in the system prompt does this on a 1.5B model. Cheap; do first.
2. **Memory inside the chat**: the host already keeps `history_messages = 20`. Check it survives follow-up windows and idle gaps within one visit.
3. **Memory across the chat (the callback)**: a 1.5B model will not reliably recall on its own. Do it deterministically: after each turn extract a few facts (likes, people, plans) into the local notes file (`host/maipai_packages/memory_notes`), then inject only the two or three notes that match the new utterance as one prompt line. The model only phrases the callback. Needs the opt-in and clear/delete controls the notes package already uses.
The four local model tiers are selected from the 2026-12-07 benchmark. None reliably produced the full warm callback from the scripted exchange, so this backlog remains about deterministic private memory across turns and visits, not a different model-size decision.

## Rules to keep
- Built-in model only; custom LLM, Home and cloud bring their own personality (owner, 2026-12-07).
- Private: notes stay on this computer, off by default or clearly shown, with a plain way to clear them.
- Replies stay short (one or two spoken sentences) and varied; no fixed canned lines.
- Test with scripted conversations (the slushy one is test one) and read the actual transcripts.

# Ask: the question-mark tile becomes an assistant (backlog)

Status: backlog, owner request 2026-12-07. Not started.

## Why
The "?" tile on the wall page opens Ask the Orb, a shake-for-an-answer game. It looks like help or an assistant, so people expect real answers and get random ones. The owner asked for a full redesign.

## Direction
- The tile becomes **Ask**: an assistant screen. Say or tap a question, get a real answer.
- Answers come from the offline tools first (time, date, countdown, math, unit conversions; see `docs/plan/local-tools-search.md` once it lands), then web search when it is on, then the AI.
- **AI is optional.** With no model reachable, Ask still answers what the tools can and says plainly what it cannot do and what to switch on.
- The orb stays as one playful mode inside Ask ("Ask the Orb"), not the tile's main meaning.

## Rules to keep
- Tools and search apply to the built-in tiny model only; a custom LLM, MaiPai Home or a cloud model brings its own (owner, 2026-12-07).
- Every error says what went wrong and what to do. Replies come from variant pools.
- Body half (screen, touch, voice) and brain half (tools, own LLM, Home adapter) both exist, or the feature hides.
- Screen changes need a real-glass devcapture before they are called done.

## First steps
1. Write the screen design (states: listening, thinking, answer, no-answer, offline) and the page placement.
2. Decide where the orb goes and whether the tile icon changes.
3. Rebuild on the tools router, not a new answer path.

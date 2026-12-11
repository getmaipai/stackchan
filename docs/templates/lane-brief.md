# Lane brief: <slice name>

First command: `bash scripts/fresh-check.sh` (stale checkout: fast-forward to origin/main before reading any code).

Goal (one sentence, user words): 
Lane: <cloud | codex | local-lane | local-claude>    Model and effort: <e.g. Luna low | Sonnet>
Spec to read (only these): docs/design/<component>.md, docs/design/INDEX.md
Files: <every file the lane may change, one path per item; nothing else is allowed> (REQUIRED)
Files you must not touch: 
Contract (types, messages, keys already decided): 
Test: <the exact command that can fail> (REQUIRED)
Done when: <the result that command must print or return, for example exit 0 and the last line> (REQUIRED)
Stop rule: after 3 failing attempts stop and report the failing output and your best guess; do not widen scope.
Output: write a short result to .runs/<slice>.result.md (what changed, test result, open questions, max 15 lines); reply with one line.
Placement (required before building): <unit | host | home-preset | Home | commons/spec> and the answers to the three questions in docs/design/repo-boundaries.md. If it is Home or commons/spec, do not build it here.
Rules: follow docs/STYLE.md writing rules; no mention of other projects or products anywhere (code, comments, commit text); do not read the whole repo; commit nothing (the dispatcher commits by file name).
Waiting: never wait with a sleep, until or while loop; run long commands through `scripts/run-bg.sh` in the background and continue; the completion notice is the trigger.

---
description: One-screen status of runs, bench trains and recent landings
---

There is no `.ledger/`. Read only `.runs/*.status` (each is `running <start>`, `ok <secs>s` or `fail rc=N <secs>s`), the newest `.runs/trains/*/result.md` header, `git log --oneline -8 origin/main` after `git fetch`, and `git worktree list`. Print at most 12 lines: each run (name, state), the last bench train verdict, the newest 5 landings, open worktrees. Do not read transcripts or logs; if a run failed, give its status line and log path.

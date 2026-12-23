Read docs/design/foundation/00-how-it-works.md first; it is generated from systems.json and code, and `stackchan map` shows the live robot.

# MaiPai StackChan

Firmware (`firmware/`) and host program (`host/`) for the StackChan robot. With your own LLM, or paired with MaiPai Home.
Org standards (writing style, privacy, PII) apply; see `getmaipai/.github`.

## Hard rules
- Shared host code comes only from the pinned `bot-host` package in commons (`docs/design/decisions.md`, 2026-12-08). Vendored copies from commons/spec stay definitions and fixtures, never host code. See docs/design/repo-boundaries.md.
- `check.sh` runs `python -m maipai_bot_host.drift_guard` (commons `docs/dev/shared-dashboard-code.md`): a module with the path or the dashboard or settings role of a shared one fails unless `docs/design/shared-code-allow.txt` lists it with a reason; the list only shrinks. A block above the search field goes through `seams.set_left_top`, never a second left column. Both bots pin the same `bot-host` tag.
- No dependency on any other MaiPai repo except the pinned `bot-host` package (no submodule, no runtime call, never Home). Shared shapes are vendored snapshots with a drift check.
- Names and credits (owner, 2026-11-18, `docs/plan/trademark-and-affiliation.md`): accurate credits, source names, URLs and provenance records may appear wherever they are useful, and the 3D model shows the real robot with its own name and marks. Required license notices stay in LICENSE, NOTICE, THIRD-PARTY.md and with the redistributed assets. The maker's marks are never used as this project's branding, and the affiliation wording comes from `docs/legal/affiliation.json`. `scripts/hygiene-check.sh` still blocks the names on the owner's private word list.
- Canned spoken replies come from variant pools (`bot-host/maipai_bot_host/reply_variants.py`, `docs/STYLE.md`), never one fixed string.
- Settings pages use the width: forms go in columns on wide screens and the page column widens, so a short form never scrolls (screenshot at about 1400px before handing over).
- No em dashes, no filler vocabulary. Every error message says what went wrong and what to do.
- An optional feature that is off costs no memory. Every firmware step runs the memory gate.
- Every feature has a body half (unit and host, always here) and a brain half (own-LLM or Home adapter). A missing brain half hides the feature.
- No face change is done until a real-glass devcapture of each changed state passes `scripts/glass-diff.py` and was opened next to its reference; a virtual render is not evidence (`docs/design/faces/glass-fidelity-plan.md`).

## Commands
- `bash scripts/fresh-check.sh` says in one line whether this checkout is current (stale: fast-forward before reading code); `check.sh` runs it first.
- Read `docs/design/CODEMAP.md` first: it names the file for each area, the two firmware patch folders and where a new patch goes.
- `bash scripts/verify.sh host|ui|fw|docs` proves a change: one result line, exit code is the verdict, log in `.runs/verify-<mode>.log`. Name the mode in the `Test:` line.
  `host` is lint, the tests the change can affect (`scripts/test-changed.py`) and `check.sh`; `ui` is screen goldens plus dashboard checks and fails on skips; `fw` replays the patch order and builds the bench image; `docs` is the docs checks.
- `bash scripts/land.sh` lands your committed branch on `origin/main` (rebase, push, one line); `bash scripts/gitx.sh <args>` is git with the https env applied.
- Search with the search tool and a path, not `cd <worktree> && grep`. `bash scripts/timeout.sh SECS cmd` stands in for a missing `timeout`.
- `bash scripts/check.sh` is the full gate (hygiene, lint, spec drift, indexes, the org standards core `std-v0.4.2`); it runs no tests. `--docs` runs only the core with the docs gate; its debt file is `docs/.docs-gate-baseline.json` and only shrinks.
- `bash scripts/publish-site.sh` builds `docs/site` (shared docs-kit) and publishes it to `gh-pages` with `--push`. Only docs with `type:` and `audience:` front matter are published.
- `bash scripts/test-all.sh` runs the complete host suite in 4 processes (builds the virtual unit renderers first); run it before landing. `bash scripts/test-fast.sh` leaves out the slow tests.
- `bash scripts/run-bg.sh NAME -- cmd...` runs a long command with output in `.runs/NAME.log`.
- `bash scripts/repo-map.sh` regenerates `docs/design/INDEX.md`.
- `bash scripts/install-hooks.sh` sets the repo-local hooks path (once per clone).

## Commons first
Every MaiPai bot follows one design, one set of standards and one machinery; each bot has its own ingredients. The deciding question for any new code, page or doc: **is it bot-neutral and reusable by another bot?** If yes, it goes into commons `bot-host`, even when this bot's hardware is the only one that can run it today; each bot declares what it implements and a later bot switches it on. If it is specific to this robot (hardware, firmware, robot SDK, this bot's own wording), it stays here. This covers the dashboard, code, README and docs.
- Checklist before writing code here: (1) does the pinned `maipai_bot_host` already have it? (2) is it bot-neutral and reusable by another bot? If yes to 2: commons worktree, tests, `bot-host-vX.Y.Z` tag, bump the pin here. A body-specific part stays here as a seam the shared code calls.
- Declare capabilities in `BotIdentity(capabilities=frozenset({...}))`; shared code asks `capabilities.supports(name)`, and a shared page hides a feature with `capabilities.when_supported(name, html)`. The names are the registry `capabilities.KNOWN`: camera, canned_clips, child_gate, egress_guard, health_panel, motion, own_brain, persistent_journal, resource_guard, speaker_id, wake_word. A capability need not be built yet to be declared or opted out of; a new name goes into the registry in commons first.
- Docs: shared user and dev pages live in commons `bot-host/docs` with `@@bot@@` and `@@command@@` tokens; this repo keeps only pages true for this robot, under other names. The README keeps the shared skeleton (what it is, install, start, where things are).
- Packages follow the shared contract in `bot-host` (0.15.0 and later): describe each as a `maipai_bot_host.packages.PackageSpec`, and a test calls `packages_contract.assert_contract(specs, source_root)` (it runs `check_package` on each).
- `scripts/boundary-check.sh` fails only on a file whose path matches a shared module (`scripts/shared-modules.txt`) or page (`scripts/shared-docs.txt`). Old copies wait in `docs/design/boundary-debt.txt`; it only shrinks.
- `scripts/cloud-label-check.sh` fails when "Cloud" is a brain-option label here; only the `uses_cloud_service` flag and its notices may say it (leftovers: `docs/design/cloud-label-allow.txt`).

## Who does the work (owner rule, 2026-11-15; binds every session here, parent and child)

Order, no exceptions (owner, 2026-11-18: "cloud" means the Claude API, billed to the organization credits on platform.claude.com, not the Claude Code web sessions and not the subscription): (1) Claude API sessions, run with `~/.local/bin/api-worker start <slug> <worktree> <brief.md>`: OpenCode on the owner's Anthropic API key, one tmux session per worktree, key saved by the owner and never typed or printed by a session; API use bills per token with no low-credit warning, so keep briefs small; (2) Codex, launched in an owned tmux session Jesse can attach to; (3) our local coder (`local-lane dispatch`, small decided tasks); (4) Claude subscription sessions (the plan, which has weekly limits).
A Claude agent here (Sonnet, Haiku or Opus) is never the first choice for edits, test fixing, builds or flashing. Using one needs a reason, written before launch, why steps 1 to 3 could not do it. When a subscription session finishes a turn, the next piece of its work moves to step 1. A parent never reports local Claude agents as "running" for work that belonged to steps 1 to 3.
API and Codex workers are one-shot runs (`opencode run`, `codex exec`): they read their brief once and cannot be steered by a message (owner finding, 2026-11-20: a "stop widening" note never arrived and cost an hour). Put the full scope, the files the worker owns, the stop point, the tests and the done criteria in the launch brief; to change course kill the tmux session and start a fresh tight worker; check progress with `git -C <worktree> log -1`, `git status` and the pane command (opencode = running, zsh = finished); never report "told the worker" as steering. One worker per disjoint file set; workers commit, never push.
This rule binds the session that dispatches work. A Codex run started by the dispatcher in an owned tmux session (`stackchan-<slug>-codex`) already is step 2: it does its brief and must not refuse, re-route or hand work back.
If this repo has no launcher for a step, fix the launcher first instead of falling back to a local agent.
Standing reason (2026-11-22): Claude API and Codex credits are out, so steps 1 and 2 are unavailable until the owner says otherwise; briefs drop the per-brief reason paragraph. Small edits (2026-11-22): a decided change of at most 3 files with a test that can fail is edited by the session that holds the context, not handed to a helper. Helpers are for parallel lanes, long builds, flashing and wide reads.

## Scope (owner rules 2026-11-15, replaced in part by decisions 1 and 3 of 2026-11-18)

Our firmware and local app bring the basics working well, private and local. A feature belongs here when it passes any of four tests: (a) body: the unit's own hardware or cue path; (b) standalone parity: what the stock robot or a leading community project does without a hub, we deliver locally as an optional package; (c) household: Home owns several-person policy, child and teen rules, recognition by name, outside services and other rooms; (d) thin connector with one owner: when paired, Home's version takes over. Optional local packages allowed without Home (decision 3): Home Assistant voice and camera snapshots, agent tools, the coding companion, and local memory for several adults as plain per-person notes files. Packages live in `host/maipai_packages/<name>/`, are off by default, cost nothing while off (imported only when switched on in `robot.toml`), import no Home code and hold no identity or household code beyond their own files. Module split: `docs/design/core-extras-modules.md`.

Enforced: `scripts/boundary-check.sh` runs in `scripts/check.sh` and fails on new Home-feature code under `host/maipai_body`, on a package under `host/maipai_packages` that imports Home code or identity modules, on the own-LLM brain importing Home code, and on a new firmware patch without a `# Placement:` line. The old modules still waiting to leave sit on `docs/design/boundary-debt.txt`, which may only shrink. Every lane brief starts with a Placement line (template: `docs/templates/lane-brief.md`).

## Fastest path (owner rule, 2026-11-15)

For every feature, pick the quickest route to a verified result and write a one-line verdict first (`PORT`, `REBUILD` or `SKIP`, with the reason) in the lane brief:
- PORT when the old patch or module applies clean or with at most about 3 conflict hunks, and the surrounding file was not rewritten upstream. Check with `git apply --check` or the patch map in `docs/design/firmware-base.md`.
- REBUILD (old code is the spec and the test, not the starting text) when the file was rewritten or moved upstream, the old code carries patches that exist only to dodge old limits, or the new base already offers the feature (see `docs/design/upstream-review.md`: HAVE and TAKE rows).
- SKIP when the feature is on the cut or dropped lists.
Never spend more than a few minutes choosing; when unsure, PORT the tests first and let them show what breaks. Run independent lanes in parallel, one owner per file set. Reuse old tests as the acceptance suite either way.

## Links Jesse can open (owner rule, 2026-11-15)

The desktop app previews a clicked file only when it sits inside one of the session's folders. At the start of a session that works in this repo from another folder, call `request_directory` for this repo's path, then link files as markdown links relative to that folder. A file outside every session folder (for example `~/esp/...`, `~/stackchan-backups/...`, `.runs/` of another checkout) is never linked as if it opens: copy a short result into this repo's `docs/` or say the full path in text and open it with `show_pane`.

## Working economically (every lane, every session)

- Read `docs/design/INDEX.md` and the one spec file for your slice; do not grep or read the whole tree.
- Long commands go through `scripts/run-bg.sh`; read the status line and the summary, never the log. Do not paste build output, test logs or diffs into a message; give the path.
- Never wait with a sleep loop (`sleep`, `until`, `while`): start helpers and long commands in the background and keep working; the completion notice is the trigger. When nothing else is left, `scripts/run-bg.sh --wait NAME` blocks until that run ends.
- Ask Jesse only for: money, something that cannot be undone, a live hub ship, a rule change, a safety gate, credentials. Landing on `main`, restarting the lab host and loading the bench robot are approved in advance. Put every question in one box at the start; never ask before a plain landing.
- Write results to `.runs/<slice>.result.md` (15 lines) and reply with one line.
- Stop after three failed attempts at the same step and report; do not widen scope.
- Use scripts for anything deterministic (hygiene check, repo map, memory summary, link check, golden diff); use a model only for judgement.
- Use the smallest model and effort that fits: Codex Luna low when Codex does it; local Claude only as the routing rule above allows (Haiku for scans, the strongest model for one bounded design or review question).
- Prefer a follow-up message to the same agent over a new brief while its context is useful; start fresh when it is large or stale.
- Never run two writers on the same files; own your directory.
- Robot and lab host are one check-out: `bash scripts/robot-lease.sh acquire <purpose>`, set `MAIPAI_LEASE_ID`, release after; restarts and pushes refuse without it (`docs/design/robot-lease.md`).
- Every sound the robot speaks is the character's one voice (owner, 2026-11-25): clips come only from `bash scripts/render-voice-clips.sh` (voice in `commons/bot-host/src/maipai_bot_host/speech/clip_voice.json`); `check.sh` fails a clip with another voice id.
- Keep this file under 100 lines; move detail to `docs/design/`.

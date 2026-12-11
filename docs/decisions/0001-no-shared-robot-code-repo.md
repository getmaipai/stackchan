---
title: "Shared host code comes only from the pinned bot-host package"
type: decision
audience: developer
status: accepted
date: 2026-11-15
---

# Shared host code comes only from the pinned bot-host package

Summary: this repo holds everything native to the StackChan robot. Shared host code comes only from the pinned `bot-host` package in commons. Shared shapes are vendored snapshots with a drift check, and shared features live in MaiPai Home.

## Context

Two robots (StackChan and Reachy Mini) and the Home hub need some of the same definitions. A third repo for shared robot code would have the same release cadence, committer audience and visibility as the robot repos, so the org rule gives it no reason to exist. The robot has about 76 KB of free internal memory, so almost nothing runs on it and "runs on the robot" says nothing about where a feature lives.

## Decision

- This repo holds the firmware, the flasher and updater, the unit protocol, the cue enforcement, the voice loop with its own-LLM brain and the body halves of each feature.
- Definitions (capability names, record shapes, fixtures) come from `commons/spec` as stamped vendored copies. They are data and fixtures, never host code.
- Features that are the same for every robot (vision and identity, watch, find and remote control, games, coding companion) live in MaiPai Home, written once against the capability API.
- Shared host code (the speech package, the brain seam and the shared config) comes only from the pinned `bot-host` package in commons, decided on 2026-12-08. Nothing else here imports, submodules or calls another MaiPai repo, and nothing calls Home.

## Consequences

- The robot is a complete private voice robot with no Home.
- A shape change goes to the spec first, then each repo re-vendors it and the drift check proves the copies match.
- `scripts/boundary-check.sh` fails on new Home-feature code in the host and on a firmware patch without a placement line.

---
title: "Basics stay in the core, extras connect to MaiPai Home"
type: decision
audience: developer
status: accepted
date: 2026-11-15
---

# Basics stay in the core, extras connect to MaiPai Home

Summary: the local app does the basics well and stays small. A feature that MaiPai Home already does is a connection to Home, not a second copy here. Only basics the robot must do alone are built in the core.

## Context

Growing the local app to hold every feature would duplicate Home and use memory the robot does not have.

## Decision

Three questions decide where a new idea goes:

1. Does it work with only the LLM and the robot?
2. Does Home already do it, or is it an integration or connection? Then connect to Home.
3. Is it a basic the robot must do alone, such as a timer that rings with the host off, its own Wi-Fi, pairing and the private-network link? Then build it small in the core.

## Consequences

- `scripts/boundary-check.sh` fails on new Home-feature code under `host/maipai_body` and on the own-LLM brain importing Home code.
- Old modules waiting to leave sit on `boundary-debt.txt` in the design folder, which may only shrink.
- Every lane brief starts with a Placement line.

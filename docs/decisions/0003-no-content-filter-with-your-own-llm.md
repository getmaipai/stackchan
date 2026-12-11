---
title: "The robot adds no content filter of its own"
type: decision
audience: developer
status: accepted
date: 2026-11-15
---

# The robot adds no content filter of its own

Summary: with your own LLM, MaiPai for StackChan adds no content filter. The connected model and the owner's persona decide what the robot says. Body safety and privacy cues stay in this repo and cannot be turned off.

## Context

The robot can run with any chat model the owner connects. A filter written here would be a weak copy of what the model or MaiPai Home already does, and would suggest a guarantee it cannot give.

## Decision

- No content filter of our own. The docs, the first-run setup and the README say so in one plain sentence.
- An optional family-friendly persona preset may ship, labeled as a prompt and not a guarantee.
- A brain such as MaiPai Home may add its own age and household gates. This repo does not weaken them.
- Body safety stays here: servo limits, slow eased moves, a volume cap, no fast flashing, and a camera cue that cannot be hidden.

## Consequences

- Responsibility for the model's output is stated plainly to the owner.
- Voice commands can never change safety settings, pairing or Wi-Fi.

## Where to read more

- [Privacy for owners](../user/privacy.md)

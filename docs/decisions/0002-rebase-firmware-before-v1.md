---
title: "Rebase the firmware onto M5Stack's pin before v1"
type: decision
audience: developer
status: accepted
date: 2026-11-15
---

# Rebase the firmware onto M5Stack's pin before v1

Summary: the firmware moves from xiaozhi-esp32 2.2.4 to M5Stack's own pin, xiaozhi-esp32 2.5.2 with M5's patch on ESP-IDF 6.1, then to 2.6.0. Patches are ported or rebuilt one by one, with the old patches as the test.

## Context

The old base was xiaozhi-esp32 2.2.4 on ESP-IDF 5.5.4, with about 130 patch files. A trial replay on the newest tree showed 39 patches conflicting and about 55 percent of the patches that touch upstream sitting in files that were rewritten.

## Decision

Rebase in two hops, one at a time. First land on M5Stack's pin (2.5.2 with M5's 11-file patch on ESP-IDF 6.1), because M5 has run it on hardware. Then bump to 2.6.0, which is additive. M5's patch fails on 2.6.0, which is why there are two hops. Use the `release/v6.1` branch of ESP-IDF, not the tag.

Each feature is a PORT, a REBUILD or a SKIP, chosen by whether its patch applies with at most about three conflict hunks.

## Consequences

- The old image keeps the rollback tag `stackchan-known-good-2026-10-20`.
- A two to three day spike on a stock M5 build measures free memory first. If the numbers are much worse than the old base, the plan is revisited before any port.
- The estimate is about 15 working days, a judgement with a range of 11 to 20.

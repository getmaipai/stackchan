---
title: "The robot and host never phone home"
type: decision
audience: developer
status: accepted
date: 2026-11-15
---

# The robot and host never phone home

Summary: the robot talks only to its host and the Wi-Fi it joined. The host calls only addresses the owner wrote in one settings file. There is no telemetry, no crash upload, no vendor account and no vendor cloud.

## Context

The product promise is private, local AI that is the owner's. A single hidden outbound call would break it, and the factory firmware depends on a vendor cloud and an account.

## Decision

- The robot connects only to the host. The host connects only to the addresses in `robot.toml`.
- The one update check is a manifest request to the chosen source, sent by the host, carrying only the firmware version.
- Updates are signed, and the signature is checked before an image is served.
- Cameras and microphones have cues that cannot be hidden, and nothing is watched in secret.

## Consequences

- It works fully offline once set up.
- A network capture that proves the list is still to be taken. Until then the claim is a design, and the docs say so.
- Egress is checked by `scripts/stackchan-egress-proof.sh` and `scripts/stackchan-no-third-party.sh`.

## Where to read more

- [Egress table](../dev/egress-table.md)

---
title: "How MaiPai for StackChan works"
type: explanation
audience: developer
---

# How MaiPai for StackChan works

The robot runs firmware that speaks one protocol to one host. The host runs on a Mac, Linux machine or Raspberry Pi 5 and calls a brain, either your own LLM or MaiPai Home. Every feature has a body half here and a brain half.

## Three layers

- **Robot (firmware).** Face, touch, servos, camera, microphones, speaker, wake word, clock, timers, Wi-Fi and pairing. It has about 76 KB of free internal memory (estimate), so it never talks to a language model.
- **Host (the `stackchan` program).** The protocol server, pairing, discovery, feature modules, config, the local API and the web app.
- **Brain.** Speech to text, the language model, text to speech, memory, vision and tools, behind interfaces the host calls.

## Two brain adapters

The standalone adapter talks to any OpenAI-compatible chat address, with `stt_url` and `tts_url` for speech and a built-in local engine when those are blank. The MaiPai Home adapter uses the hub's published HTTP API for turns, identity, memory and household rules, and does nothing unless configured. Both use the same record shapes.

## Every feature has two halves

The body half is the trigger, the face and servo behavior, the sound and the screen cue. It always lives here. The brain half needs knowledge or judgement. When a brain half is missing, the feature hides itself and shows no raw error.

## Where the choices are recorded

Each choice has its own page in the [decision index](index.md). For the full layer tour read the [developer overview](../dev/overview.md).

---
title: "Pick hardware and a model"
type: explanation
audience: user
---

# Pick hardware and a model

How well the robot answers depends on the computer and the model behind it. The robot, the host program and MaiPai for StackChan do the same work either way. Your language model decides how fast and how well it answers.

## Where the host runs

The host is built and tested on a Mac with Apple silicon. It needs Python 3.12 or newer and a service manager that keeps it running. Linux (a systemd user unit) and Raspberry Pi are supported in the code and the unit is tested, but we have not run the host on one yet, so they are untested. We have not tested a Raspberry Pi 4 or a Raspberry Pi 5, and nothing in the repository rules either one out. Windows has service code (a scheduled task) that is written and not tested. Other computers that run Python 3.12 and a service manager may work; we cannot promise it.

## What depends on your model

| Depends on your model and its hardware | Does not depend on it |
|---|---|
| How soon the first word comes after you stop talking | The wake cue and the listening light |
| How good, correct and natural the answers are | "Stop", mute, volume and brightness |
| Whether it follows a request that needs the model to pick an action, such as a scene | Timers and alarms, which you set and cancel by voice with no model, and the clock |
| How steady it is over a long talk | Faces and reactions |
| Speech in Spanish, and how it handles other languages | The camera switch and the mute switch |

A small model on a modest computer answers fast and gets simple things right. A big model answers better but needs more memory and more time. The robot reacts at once either way, because those parts run on the robot.

## A rough guide

- **A 4B-class model** answers in under 400 ms to the first token once it is warm. It is a good start on a small host.
- **A 27B-class model** gives better answers, but on a weak computer the first word is slow. It needs a computer built for it.
- **Memory is the limit.** The model must fit in the computer's memory with room left for everything else.

As a rough rule for common compressed models, count the model's file size plus a few more gigabytes for the conversation. A 4B model is about 3 GB, an 8B model about 5 to 6 GB, and a 27B model about 16 to 18 GB. These are estimates. Check the size of the file you download.

These are design-note figures; measured numbers come before release.

## Host a model

The host can install and run a small model itself: see [Install the small stack](local-stack.md). For a bigger model, the host asks a model server over the network, using the OpenAI-compatible chat address that most local model apps offer. You need one of those running somewhere you control.

1. **Pick a model server app** that can load a model and serve an OpenAI-compatible chat address. Apps such as Ollama, LM Studio, llama.cpp's server and vLLM do this.
2. **Download a model** that fits your computer's memory, and load it in the app.
3. **Turn on the server** and note its address. It looks like `http://192.0.2.10:8080/v1`. Replace the numbers with your computer's address.
4. **Let the host reach it.** If the model runs on a different computer from the host, make the server listen on your network, not only on that computer. Keep it on a network you trust.
5. **Type that address** on the AI page ([Use your own stack](use-your-own-stack.md)), then run `stackchan check`. You'll know it worked when the check lists the model and every line says ok.

If you use a model that cannot call actions, the voice commands still work. See [If answers are slow or wrong](#if-answers-are-slow-or-wrong).

## If answers are slow or wrong

| What you see | What went wrong | What to do |
|---|---|---|
| A long wait before the first word | The model is too big for the computer, or it was not loaded yet | Pick a smaller model, or ask the first question again after it warms up |
| Wrong or odd answers | The model is too small for the job | Try a larger one |
| It ignores a request to do something, such as show a scene | The model does not call actions well | Use the voice commands, or try a model that supports tools |
| Answers cut off or repeat | The computer ran short of memory | Close other programs, or use a smaller model |

Run `stackchan check` after you change the model.

## Still need help?

Run `stackchan check`, then read [Troubleshooting](troubleshooting.md). If that does not fix it, open an issue on the Issues tab and tell us what you saw.

# MaiPai for StackChan

### Custom firmware and a host program for your StackChan desk robot. Private and local.

[Documentation](docs/user/index.md) · [Try the playground](https://getmaipai.github.io/stackchan/playground/) · [Install](docs/user/install-the-host.md) · [Releases](https://github.com/getmaipai/stackchan/releases) · [Sponsor](https://github.com/sponsors/JesseWebDotCom)

![The virtual StackChan playground: a 3D robot, its screen and the tool panel.](docs/images/hero-playground.gif)

*Try it with no robot: the virtual playground, drawn by the virtual renderer (not a real unit). It runs in your browser at [getmaipai.github.io/stackchan/playground](https://getmaipai.github.io/stackchan/playground/), with no install and no server (physics mode is not included), or on your computer. See [Try the virtual playground](docs/user/try-the-virtual-playground.md).*

![The robot talking, dancing, showing rain and opening its games page.](docs/images/hero-robot.gif)

*The robot's screen as drawn by the virtual renderer, with no cloud involved. This is not a recording of a real unit.*

Custom firmware for the [StackChan](https://github.com/m5stack/StackChan) desk robot, plus a small host program. Private and local: your robot talks to an AI you choose, and nothing leaves your home unless you point it there.

- **Works on its own.** Faces, touch, timers, alarms, games and dances run on the robot with no host and no cloud.
- **Your brain, your choice.** Use MaiPai Mini AI (the host downloads and runs a small model for you, in four sizes from Tiny to Large), your own model server, or MaiPai Home. See [choose your AI](docs/user/choose-a-brain.md).
- **Recent facts, off when you want.** With Mini AI the robot can look up news and quick facts (Wikipedia, Google News, Bing News or a search engine). Switch it off in **Settings**, **AI**, **Web search**.
- **Your voice, tested before you pick it.** Play each voice on the robot from the voice picker. See [voices](docs/user/voices.md).
- **Updates you press.** The **Updates** block lists every part of Mini AI with a newer version. Nothing changes until you press **Update**, and your current AI keeps working meanwhile. See [update Mini AI](docs/user/mini-ai-updates.md).
- **Safe by design.** A lock, mute and camera-off switches, and cues that cannot be hidden when the robot listens or watches.
- **Take it anywhere.** On any Wi-Fi the robot joins your own private Tailscale network by itself and reaches your host; at home it never starts. See [use it away from home](docs/user/use-it-anywhere.md).
- **Six languages**, switched at run time, no reflash.

## Getting started

1. [Install the host](docs/user/install-the-host.md) on a computer that stays on. It is built and tested on a Mac; Linux and Raspberry Pi are untested (see [where the host runs](docs/user/hardware-and-models.md)). It runs as a service and starts at login.
2. Open the host's page, plug the robot in with a USB-C cable and press **Adopt**. The wizard names the robot, sets Wi-Fi and your AI, then writes the robot. The [web flasher](docs/user/web-flasher.md) is the alternative from another computer (not published yet; [build from source](docs/dev/build-from-source.md) works today).
3. Follow [Getting started](docs/user/getting-started.md). About 20 minutes the first time.

## Status

The first release is being finalized. Saying "stop" while the robot talks does not stop it yet. What is proven only on a computer and what is proven on a real robot is listed on [the readiness page](docs/plan/release-readiness.md). Each release is scanned for leaked secrets, vulnerable dependencies and unexpected network calls; results and gaps are in [SECURITY.md](SECURITY.md), and [VERIFY.md](VERIFY.md) has a prompt to check it yourself.

MaiPai for StackChan is an independent project providing custom firmware and tools for the M5Stack StackChan robot. It is not affiliated with, endorsed by, or sponsored by M5Stack or the original StackChan creators. Product names and trademarks belong to their respective owners.

## Documentation

- [User docs](docs/user/index.md): everything the robot does, and how to set it up.
- [Troubleshooting](docs/user/troubleshooting.md): run `stackchan check` first.
- [Developer docs](docs/dev/index.md): how it fits together, building from source and [contributing](docs/dev/contributing.md).
- [Decisions](docs/decisions/index.md): why it is built this way.
- Report a bug or ask for a feature on the [Issues tab](https://github.com/getmaipai/stackchan/issues).

## How it was built

MaiPai for StackChan was built with the help of AI. All code is tested and scanned before release.

## Sponsor

MaiPai is free and open source. Sponsorships pay for the hardware and time it takes to build and test it. [Sponsor on GitHub](https://github.com/sponsors/JesseWebDotCom).

<details>
<summary>Legal notice</summary>

MaiPai is open-source software for personal, self-hosted, non-commercial use by you and your household. It is not affiliated with, endorsed by, or sponsored by any platform it can connect to. All product names and trademarks belong to their respective owners. You are responsible for complying with the terms and laws that apply to you and the services you access.

</details>

Support this project: [GitHub Sponsors](https://github.com/sponsors/JesseWebDotCom).

Code and documentation are licensed under [AGPL-3.0](LICENSE).

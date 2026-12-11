---
title: "Time"
type: explanation
audience: user
---

# Time

The robot gets its time from your computer by default. Nothing outside your home is contacted. You can pick a public time server instead, per robot, on **System**, then **Time**.

## What the page has

- **Time zone.** The zone the robot shows. It is the same setting as the time zone under System, Advanced.
- **Time source.** One of:
  - **This computer** (the default). The robot asks your host. Private.
  - A short list of public servers, each with its address in view: NTP Pool (`pool.ntp.org`), Cloudflare (`time.cloudflare.com`), Google (`time.google.com`), Apple (`time.apple.com`), NIST (`time.nist.gov`) and Microsoft (`time.windows.com`).
  - **My own server.** Type a name like `time.example.com` or an address like `192.0.2.10`. A name uses letters, digits, dots and dashes, up to 63 characters. Anything else gets the message "That is not a server name or address. Use a name like time.example.com or an address like 192.0.2.10."
- **Test the server.** One question from this computer to the server, then a plain answer such as "This computer is 12 ms ahead of time.google.com", or "No answer from that server in 3 seconds. Check the name." The test measures this computer's clock, not the robot's, and it sends one packet only when you press the button. It tests any address you type, including one on your own network.

Under the choice, one line says how the last sync went: "Last synced 3 minutes ago, 12 ms off", "Has not synced yet", "No reply from the server" or "The network is down".

## Privacy

Choosing a public server means the robot (or this computer, when you press Test) contacts it. The default contacts nothing outside your home. The table of connections is in [the egress table](../dev/egress-table.md).

## Each robot has its own choice

The choice is saved per robot on this computer. A robot that is off keeps it and gets it when it reconnects.

## Older firmware

A robot whose firmware has no time server setting shows the page with the controls off and one line: "This robot's firmware cannot change its time server yet. Update the firmware." Your choice is kept and goes to the robot after the update.

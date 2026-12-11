#!/usr/bin/env python3
# Placement: host tooling (manual probe; docs/design/mini-personality.md). Upstream: none.
"""Run the scripted warm conversations against a live local model and print the transcripts.

Drives the real `OwnLLMBrain` (tone block, identity line, chat memory, notes file) with the built-in-model gate forced on, so what
the model sees is what the host would send. Notes go to a throwaway folder; nothing touches the live host, the robot or its settings.
Only the model server you name is called, and no sound is made. The process lowers its own priority (nice 19).

    python3 scripts/personality-probe.py                      # the live 1.5B on 127.0.0.1:8081
    python3 scripts/personality-probe.py --runs 5             # repeat the three chats 5 times, then summarize
    python3 scripts/personality-probe.py --also http://127.0.0.1:8082 --also-label "Qwen3 4B"   # a larger server, same script

Not run by tests or by check.sh: a model's words vary from run to run, so the pass or fail checks live in host/tests/test_chat_memory.py
with a fake model. This script shows what a real model does with the same prompts.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))

# Each chat: the three turns and the words that show the model brought the remembered thing back on the third.
CHATS = {
    "slushies (the prompt's own example, so a copy proves little)": (["I'm making slushies.", "Cherry.", "My wife just got home."], r"slush|cherry|share|drink"),
    "cookies (not in the prompt)": (["I'm baking cookies.", "Chocolate chip.", "My husband just came home."], r"cooki|chocolate|baking|share|treat"),
    "painting (not in the prompt)": (["I'm painting my bedroom.", "Light blue.", "My sister is visiting tomorrow."], r"paint|blue|bedroom|show|room"),
}
OTHER = [
    ("A fact (no question back)", "How tall is the Eiffel Tower?"),
    ("A command (no question back)", "Tell me a short joke."),
    ("Unrelated, nothing remembered should be brought up", "What is the capital of France?"),
    ("Who it is and how to wake it", "How do I wake you up?"),
]


def reachable(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=3) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def plain(reply: str) -> str:
    return " ".join(re.sub(r"\[[^\]]*\]", "", reply).split())


def make_brain(url: str, model: str, folder: Path):
    """The real brain pointed at ``url``. The built-in-model gate is forced on: this is a probe of the built-in prompt."""
    toml = folder / "robot.toml"
    toml.write_text(f'brain = "llm"\nbrain_route = "custom"\n[llm]\nurl = "{url}"\nmodel = "{model}"\n[packages.memory_notes]\nfolder = "{folder / "notes"}"\n', encoding="utf-8")
    os.environ["MAIPAI_ROBOT_TOML"] = str(toml)
    os.environ["MAIPAI_BOT_DATA_DIR"] = str(folder / "host-data")
    from maipai_bot_host.brain import local_tools

    local_tools.built_in_model_active = lambda _config: True
    from maipai_bot_host.brain.own_llm import OwnLLMBrain
    from maipai_bot_host.config import LlmConfig
    from maipai_bot_host.reply_tags import persona_with_tags

    persona = persona_with_tags(LlmConfig().persona)  # the live hub asks for mood tags (emotion faces are on by default)
    brain = OwnLLMBrain(LlmConfig(url=url, model=model, persona=persona, timeout_seconds=120.0, keep_warm_seconds=0))
    brain.handlers = [brain.chat_memory]  # no web search and no calculator: only the memory and the model
    return brain


def turn(brain, text: str, unit: str, name: str = "Cosmo") -> tuple[str, str]:
    """(reply, the "You remember" line the model was given or "")."""
    from maipai_bot_host.brain.interface import TurnRequest

    seen: dict = {}
    real_post = brain._session.post

    def spy(url, **kwargs):
        seen["system"] = kwargs["json"]["messages"][0]["content"]
        seen["user"] = kwargs["json"]["messages"][-1]["content"]
        return real_post(url, **kwargs)

    brain._session.post = spy
    events = list(brain.stream_turn(TurnRequest(text, conversation_id=unit, robot_name=name)))
    brain._session.post = real_post
    line = next((p for p in seen.get("user", "").split("\n") if p.startswith("(You remember:")), "")
    return plain(events[-1].reply_text), line


def run_once(url: str, model: str, label: str, verbose: bool = True) -> dict:
    result: dict = {"label": label, "chats": {}}
    for title, (script, callback_words) in CHATS.items():
        folder = Path(tempfile.mkdtemp(prefix="personality-probe-"))
        brain = make_brain(url, model, folder)
        if verbose:
            print(f"\n### {label}: {title}\n")
        replies = []
        for said in script:
            reply, remembered = turn(brain, said, "probe-unit")
            replies.append((reply, remembered))
            if verbose:
                print(f"Person: {said}\nRobot: {reply}\n[remembered line given to the model: {remembered or 'none'}]\n")
        notes = "\n".join(p.read_text(encoding="utf-8").strip() for p in sorted((folder / "notes").glob("chat-*.md"))) if (folder / "notes").exists() else ""
        if verbose:
            print(f"Notes file after the chat:\n{notes or '(empty)'}\n")
        result["chats"][title] = {
            "q1": replies[0][0].rstrip().endswith("?"),
            "q2": replies[1][0].rstrip().endswith("?"),
            "injected": bool(replies[2][1]),
            "callback": bool(re.search(callback_words, replies[2][0], re.I)),
        }
    folder = Path(tempfile.mkdtemp(prefix="personality-probe-"))
    brain = make_brain(url, model, folder)
    brain_turns = {}
    for title, said in OTHER:
        reply, remembered = turn(brain, said, "probe-unit")
        brain_turns[title] = (said, reply, remembered)
        if verbose:
            print(f"{title}\nPerson: {said}\nRobot: {reply}\n[remembered line: {remembered or 'none'}]\n")
    result["fact_plain"] = not brain_turns[OTHER[0][0]][1].rstrip().endswith("?")
    result["command_plain"] = not brain_turns[OTHER[1][0]][1].rstrip().endswith("?")
    result["unrelated_clean"] = not brain_turns[OTHER[2][0]][2]
    result["wake"] = bool(re.search(r"hi,? stack ?chan", brain_turns[OTHER[3][0]][1], re.I)) and not re.search(r"mai ?pai", brain_turns[OTHER[3][0]][1], re.I)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8081", help="the live built-in model server (default: %(default)s)")
    parser.add_argument("--model", default="qwen2.5-1.5b", help="the model name sent to the server (default: %(default)s)")
    parser.add_argument("--label", default="Qwen2.5 1.5B (the live built-in model)")
    parser.add_argument("--also", help="a second, larger local model server to run the same script against")
    parser.add_argument("--also-model", default="local")
    parser.add_argument("--also-label", default="a larger local model")
    parser.add_argument("--runs", type=int, default=1, help="repeat the three chats this many times and print a summary")
    args = parser.parse_args()
    try:
        os.nice(19)
    except OSError:
        pass
    targets = [(args.url, args.model, args.label)]
    if args.also:
        targets.append((args.also, args.also_model, args.also_label))
    code = 0
    for url, model, label in targets:
        if not reachable(url):
            print(f"No model answered at {url}. Start it (or skip --also) and run the probe again.", file=sys.stderr)
            code = 1
            continue
        rows = [run_once(url, model, label, verbose=(n == 0)) for n in range(max(1, args.runs))]
        if len(rows) > 1:
            print(f"\n### {label}: summary of {len(rows)} runs")
            for title in CHATS:
                for key, what in (
                    ("q1", "asked a friendly question after the first sentence"),
                    ("q2", "asked a question after the short answer"),
                    ("injected", "was given the remembered note when the person came up"),
                    ("callback", "mentioned the remembered thing when the person came up"),
                ):
                    print(f"- {title}: {sum(1 for r in rows if r['chats'][title][key])} of {len(rows)} {what}")
            for key, what in (
                ("fact_plain", "answered the fact with no question back"),
                ("command_plain", "answered the command with no question back"),
                ("unrelated_clean", "was given no note for the unrelated question"),
                ("wake", "named the real wake phrase and never said MaiPai"),
            ):
                print(f"- {sum(1 for r in rows if r[key])} of {len(rows)}: {what}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())

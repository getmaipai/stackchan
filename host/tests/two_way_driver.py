"""Drive one heard line through the pieces the two-way conversation uses, for tests that check what a spoken phrase does.

Production code only: `_local_phrase` and `_sight_phrase` (the phrases the unit answers itself), and `OwnBrain._sentences` (the own model's
reply). The only thing here is the glue a conversation adds: say the line, then end the turn when the phrase asks.
"""

from __future__ import annotations

import asyncio
import threading


async def drive(bridge, text: str, device: str = "device", session: str = "session") -> None:
    from maipai_body.bodies.stackchan.own_brain import OwnBrain

    playback = bridge._new_playback(device, threading.Event())
    answer = bridge._repeat_answer(text, session)
    if answer is not None:
        if answer.kind == "say":
            await asyncio.to_thread(bridge._say, playback, "", "", answer.line)
            bridge._breaker.note_speech()
        elif answer.kind == "replay":
            await bridge._replay(session, playback, answer)
        return
    phrase = await bridge._local_phrase(text, device)
    if phrase is None:
        phrase = await bridge._sight_phrase(text)
    if phrase is not None:
        if phrase.line:
            await asyncio.to_thread(bridge._say, playback, "", "", phrase.line, phrase.row_chars)
            bridge._breaker.note_speech()
        if phrase.reaction_ended:
            bridge._reaction_ended_at = bridge._clock()
        if phrase.go_idle:
            bridge._quiet_idle.add(session)
            await bridge._go_idle(device)
        return
    brain = OwnBrain(bridge)
    loop = asyncio.get_running_loop()
    spoken = await asyncio.to_thread(lambda: list(brain._sentences(text, device, threading.Event(), loop)))
    for sentence in spoken:
        await asyncio.to_thread(bridge._say, playback, "", "", sentence)
    if spoken:  # the conversation keeps what was said, with its audio, for "say that again"
        bridge._keep_for_repeat(session, " ".join(spoken), playback, None)


async def run_turn(bridge, session: str, device: str, capture) -> None:
    """Stands where the old `bridge._run(session, device, capture)` stood in a test: hear one utterance from the test's fake speech
    client, then drive it as the two-way conversation does. A line that is not a final transcript starts no turn."""
    client = bridge.stt_factory(None, None)
    result = await asyncio.to_thread(client.run, capture)
    if getattr(result, "kind", "") != "final" or not (getattr(result, "text", "") or "").strip():
        return
    await drive(bridge, result.text, device, session)

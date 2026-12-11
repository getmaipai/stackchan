from __future__ import annotations

import pytest

from maipai_bot_host.brain.interface import TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain, spoken_text
from maipai_body.config import LlmConfig


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("**Hello** there", "Hello there"),
        ("This is *really* good", "This is really good"),
        ("__bold__ and _soft_ and ~~gone~~", "bold and soft and gone"),
        ("- apples", "apples"),
        ("* oranges", "oranges"),
        ("3. Third item", "Third item"),
        ("## Big heading", "Big heading"),
        ("Run `ls -la` now", "Run ls -la now"),
        ("```python\nprint(1)\n```", "print(1)"),
        ("See [the docs](https://example.com/a) please", "See the docs please"),
        ("Visit https://example.com/x now", "Visit now"),
        ("It is 3:30 now", "It is 3:30 now"),
        ("It's 50% off", "It's 50% off"),
        ("A well-known fact, pi is 3.14", "A well-known fact, pi is 3.14"),
        ("snake_case stays", "snake_case stays"),
        ("| a | b |", "a b"),
        ("Wow!!!! Really????", "Wow! Really?"),
        ("Smile \U0001F600", "Smile \U0001F600"),
        ("**", ""),
        ("- ", ""),
    ],
)
def test_spoken_text(raw, expected):
    assert spoken_text(raw) == expected


def test_streamed_markdown_reaches_the_speaker_plain():
    class Response:
        headers = {"Content-Type": "text/event-stream; charset=utf-8"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def raise_for_status(self):
            return None

        def iter_lines(self, **kw):
            yield 'data: {"choices":[{"delta":{"content":"**Hello** there. "}}]}'
            yield 'data: {"choices":[{"delta":{"content":"**"}}]}'
            yield "data: [DONE]"

    class Session:
        def post(self, url, json=None, **kw):
            return Response()

    spoken: list[str] = []
    brain = OwnLLMBrain(
        LlmConfig(url="http://llm.example.com", model="m"), session=Session(), on_sentence=spoken.append
    )
    events = list(brain.stream_turn(TurnRequest("hi")))
    assert spoken == ["Hello there."]
    assert [e.delta_text for e in events if e.delta_text] == ["Hello there."]

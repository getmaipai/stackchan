"""The owner's own model as a plain function ``ask(prompt) -> text`` for the interpreter (an OpenAI-style chat address from `[llm]` in robot.toml).

Nothing is sent anywhere else; the address is the one the owner set. A missing address raises when the function is made, an unreachable model raises when it is called."""

from __future__ import annotations

import os

import requests


def chat_function(url: str, model: str = "", api_key_env: str = "", timeout: float = 20.0):
    if not url:
        raise ValueError("No model address is set. Choose your AI on the AI page, then try again.")
    base = url.rstrip("/")
    endpoint = base if base.endswith("/chat/completions") else base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    headers = {"Authorization": "Bearer " + os.environ[api_key_env]} if api_key_env and os.environ.get(api_key_env) else {}

    def ask(prompt: str) -> str:
        body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "stream": False}
        if model:
            body["model"] = model
        reply = requests.post(endpoint, json=body, headers=headers, timeout=timeout)
        reply.raise_for_status()
        return reply.json()["choices"][0]["message"]["content"] or ""

    return ask

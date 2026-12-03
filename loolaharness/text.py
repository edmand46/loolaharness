"""Small text helpers used by several modules: trimming and token estimates."""
from __future__ import annotations

import json
from typing import Any


def clip_text(text: str, limit: int) -> str:
    """Keep the head and the tail of `text`; the marker in between says how much went
    missing. Tool output and replies are clipped this way because the interesting part is
    often at the end — pytest's counts, the last lines of a traceback. A limit too small
    to leave room for a tail keeps the head alone."""
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    tail = max(0, limit - head - 60)
    # `text[-0:]` is the whole text, hence the guard: no room for a tail means no tail.
    return text[:head] + f"\n...[{len(text) - head - tail} chars clipped]...\n" + (text[-tail:] if tail else "")


def truncate_line(text: str, limit: int) -> str:
    """Cut a single-line quote at `limit` characters, marking the cut with an ellipsis."""
    return text if len(text) <= limit else text[:limit - 1] + "…"


def estimate_tokens(text: str) -> int:
    """Characters divided by four: crude, but the same yardstick everywhere."""
    return max(1, len(text) // 4)


def estimate_messages(messages: list[dict[str, Any]]) -> int:
    """The estimate for a chat history: four tokens of framing per message, content as text."""
    total = 0
    for message in messages:
        total += 4
        content = message.get("content")
        if isinstance(content, str):
            total += estimate_tokens(content)
        for tool_call in message.get("tool_calls") or []:
            total += estimate_tokens(json.dumps(tool_call)) + 8
    return total

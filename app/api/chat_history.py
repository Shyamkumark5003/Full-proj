"""Keep the server-side chat history short without breaking tool-call sequences."""
from __future__ import annotations

MAX_HISTORY_MESSAGES = 40


def trim_history(history: list[dict], limit: int = MAX_HISTORY_MESSAGES) -> list[dict]:
    """Keep the last `limit` messages, starting at a user message.

    Starting at a user message guarantees that a tool result is never kept
    without the assistant message that asked for it.
    """
    if len(history) <= limit:
        return list(history)
    tail = history[-limit:]
    for index, message in enumerate(tail):
        if message.get("role") == "user":
            return tail[index:]
    return []

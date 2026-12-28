"""The last few messages of the chat, so "mail that to jane@acme.com" knows what "that" is."""

from collections import deque

_turns: deque[tuple[str, str]] = deque(maxlen=8)  # (who, text); kept in memory only


def remember(who: str, text: str) -> None:
    _turns.append((who, text[:1200]))


def recent_chat() -> str:
    return "\n".join(f"{who}: {text}" for who, text in _turns)

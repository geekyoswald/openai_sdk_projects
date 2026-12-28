"""The draft that is waiting for your approval.

It is saved to a small file, so a server restart doesn't lose it, and it expires after an hour.
"""

import json
import time
from pathlib import Path

PENDING_FILE = Path(__file__).resolve().parent.parent / "pending_draft.json"
MAX_AGE_SECONDS = 3600


def save(state: dict) -> None:
    PENDING_FILE.write_text(json.dumps({**state, "created": time.time()}))


def load() -> dict | None:
    """The waiting draft, or None if there isn't one (or it is too old)."""
    if not PENDING_FILE.exists():
        return None
    state = json.loads(PENDING_FILE.read_text())
    if time.time() - state["created"] > MAX_AGE_SECONDS:
        clear()
        return None
    return state


def clear() -> None:
    PENDING_FILE.unlink(missing_ok=True)

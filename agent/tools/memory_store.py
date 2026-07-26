"""
In-memory agent memory store with read/write instrumentation hooks.

Simulates vector memory / conversation history retrieval.
"""

from __future__ import annotations

import time
from typing import Any

# Shared in-process memory (demo purposes)
_MEMORY_STORE: dict[str, dict[str, Any]] = {}


def memory_write(key: str, value: Any, run_id: str) -> dict[str, Any]:
    """Store a value in agent memory."""
    time.sleep(0.05)
    _MEMORY_STORE[key] = {"value": value, "run_id": run_id, "timestamp": time.time()}
    return {"key": key, "operation": "write", "success": True, "size_bytes": len(str(value))}


def memory_read(key: str) -> dict[str, Any]:
    """Retrieve a value from agent memory."""
    time.sleep(0.03)
    entry = _MEMORY_STORE.get(key)
    if entry is None:
        return {"key": key, "operation": "read", "found": False, "value": None}
    return {"key": key, "operation": "read", "found": True, "value": entry["value"]}


def memory_list(prefix: str = "") -> dict[str, Any]:
    """List memory keys matching a prefix."""
    keys = [k for k in _MEMORY_STORE if k.startswith(prefix)]
    return {"prefix": prefix, "keys": keys, "count": len(keys)}

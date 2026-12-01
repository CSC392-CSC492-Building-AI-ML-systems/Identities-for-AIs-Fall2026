"""Bounded local chat context; not model attribution evidence or provider session IDs."""
from __future__ import annotations
import hashlib
import json


def connection_scope(provider, routing, expected, revision, key, link):
    # A credential change also breaks continuity. Never store the raw key here.
    data = [provider, routing, expected, revision, hashlib.sha256(key.encode()).hexdigest(), link]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def bounded_history(turns):
    """Keep the most recent contiguous complete pairs; never cut a reply in half."""
    result = []
    total = 0
    for turn in reversed(turns[-4:]):
        prompt, reply = turn.get('prompt'), turn.get('reply')
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt)>8000 or not isinstance(reply, str):
            break
        size = len(prompt)+len(reply)
        if total+size>24000:
            break
        result.insert(0, {'prompt':prompt,'reply':reply})
        total += size
    return result

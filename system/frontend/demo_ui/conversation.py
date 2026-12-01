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


# UI session state only. Stored encrypted jobs and deployment history are not deleted.
CHAT_STATE = ('chat_context_turns', 'chat_transcript', 'chat_submitted_job',
              'chat_pending_prompt', 'chat_review_index', 'chat_review_job',
              'live_job', 'poll_error', 'auto_poll', 'resume_job')


def clear_conversation(state):
    for key in CHAT_STATE:
        state.pop(key, None)


def sync_scope(state, scope, *, pending=False):
    """Never mix displayed transcripts or provider history across connections."""
    if pending or state.get('chat_scope') == scope:
        return False
    clear_conversation(state)
    state['chat_scope'] = scope
    return True


def retain_turn(state, job_id, scope, turn, *, analysis_failed=False):
    """Store a UI snapshot; append context once, only for a locally submitted turn.

    A successfully delivered original reply remains valid conversation context even
    if subsequent fingerprinting fails. Retrieved jobs never seed provider history.
    """
    snapshot = dict(turn)
    snapshot['_analysis_failed'] = analysis_failed
    archive = dict(state.get('chat_transcript', {}))
    # Explicitly retrieved historical jobs remain separate from this conversation.
    if state.get('chat_submitted_job') != (job_id, scope) and job_id not in archive:
        return
    archive[job_id] = snapshot
    state['chat_transcript'] = dict(list(archive.items())[-20:])
    if state.get('chat_submitted_job') == (job_id, scope):
        if isinstance(turn.get('reply'), str):
            state['chat_context_turns'] = bounded_history(state.get('chat_context_turns', []) + [turn])
        state.pop('chat_submitted_job', None)
        state.pop('chat_pending_prompt', None)

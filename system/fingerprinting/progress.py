"""Optional job-local telemetry. No model evidence, credentials or decision inputs."""
from contextlib import contextmanager
from contextvars import ContextVar

METHODS = frozenset(('random_forest', 'harness', 'lora'))
PHASES = frozenset(('collecting', 'identifying'))
_sink = ContextVar('fingerprinting_progress_sink', default=None)
_issue_sink = ContextVar('fingerprinting_provider_issue_sink', default=None)

@contextmanager
def observe_progress(sink, issue_sink=None):
    token = _sink.set(sink)
    issue_token = _issue_sink.set(issue_sink)
    try:
        yield
    finally:
        _issue_sink.reset(issue_token)
        _sink.reset(token)


def emit_progress(method, phase):
    if method not in METHODS or phase not in PHASES:
        return
    sink = _sink.get()
    if sink is not None:
        try:
            sink(method, phase)
        except Exception:
            # Presentation telemetry must never change an identification decision.
            pass


def emit_provider_issue(error):
    """Pass a provider exception to the worker's sanitizing observer only."""
    sink = _issue_sink.get()
    if sink is not None:
        try:
            sink(error)
        except Exception:
            pass

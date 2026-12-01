"""Safe local diagnostics. Never display remote messages, headers or secrets."""
from .openai import ProviderRequestError

SAFE_CODES = frozenset({
    'provider_credentials_rejected', 'provider_rate_limited',
    'provider_invalid_request', 'provider_timeout', 'provider_connection_failed',
    'provider_failed', 'provider_incomplete_response', 'provider_empty_response',
})


def safe_code(error):
    if isinstance(error, ProviderRequestError) and error.code in SAFE_CODES:
        return error.code
    return 'provider_failed'


def safe_completion(error):
    value = getattr(error, 'completion', None)
    allowed = {'STOP', 'MAX_TOKENS', 'SAFETY', 'RECITATION', 'OTHER', 'BLOCKLIST',
               'PROHIBITED_CONTENT', 'SPII', 'MALFORMED_FUNCTION_CALL', 'prompt_blocked',
               'end_turn', 'max_tokens', 'stop_sequence', 'tool_use', 'pause_turn', 'refusal',
               'completed', 'incomplete', 'failed', 'cancelled', 'in_progress', 'queued',
               'stop', 'length', 'load', 'unload', 'unknown_or_missing'}
    return value if isinstance(value, str) and value in allowed else 'not_available'


class ResponseSummary:
    """HTTPX response hook: record only status and allowlisted completion metadata."""
    def __init__(self, provider):
        self.provider = provider
        self.status = None
        self.completion = 'not_available'

    def __call__(self, response):
        self.status = response.status_code
        if not 200 <= self.status < 300:
            return
        try:
            response.read()
            data = response.json()
            if self.provider == 'google':
                if data.get('promptFeedback', {}).get('blockReason'):
                    self.completion = 'prompt_blocked'
                    return
                value = data['candidates'][0]['finishReason']
                allowed = {'STOP', 'MAX_TOKENS', 'SAFETY', 'RECITATION', 'OTHER', 'BLOCKLIST', 'PROHIBITED_CONTENT', 'SPII', 'MALFORMED_FUNCTION_CALL'}
            elif self.provider == 'anthropic':
                value = data.get('stop_reason')
                allowed = {'end_turn', 'max_tokens', 'stop_sequence', 'tool_use', 'pause_turn', 'refusal'}
            elif self.provider == 'openai':
                value = data.get('status')
                allowed = {'completed', 'incomplete', 'failed', 'cancelled', 'in_progress', 'queued'}
            else:
                value = data.get('done_reason')
                allowed = {'stop', 'length', 'load', 'unload'}
            self.completion = value if isinstance(value, str) and value in allowed else 'unknown_or_missing'
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.completion = 'unknown_or_missing'

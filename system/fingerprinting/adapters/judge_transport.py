"""Bounded live judge transport for catalog-reference Harness workers.

No change to the pinned artifact's prompt construction or rules. Called only
inside the worker after operator and job consent checks in the live backend.
"""
from __future__ import annotations
import os
import json
import re
import httpx

ROUTES = {
    'google': ('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', 'GEMINI_API_KEY'),
    'openai': ('https://api.openai.com/v1/chat/completions', 'OPENAI_API_KEY'),
}


class JudgeDiagnosticError(RuntimeError):
    def __init__(self, category):
        self.category=category
        super().__init__(category)


def call_judge(provider, model, messages, *, client=None):
    if provider not in ROUTES:
        raise RuntimeError('Unsupported judge provider')
    url, env = ROUTES[provider]
    key = os.environ.get(env, '').strip()
    if not key:
        raise JudgeDiagnosticError('judge_credentials')
    owned = client is None
    if owned:
        client = httpx.Client(timeout=90, trust_env=False, follow_redirects=False)
    body = {'model':model, 'messages':messages}
    if provider == 'google':
        body.update(temperature=0, max_tokens=4096)
    else:
        body['max_completion_tokens'] = 2048
    try:
        response = client.post(url, headers={'Authorization':f'Bearer {key}', 'Content-Type':'application/json'}, json=body, follow_redirects=False)
        if not 200 <= response.status_code < 300:
            status=response.status_code
            category=f'judge_http_{status}' if status in (400,401,403,404,429) else 'judge_http_5xx' if 500<=status<600 else 'judge_http_other'
            raise JudgeDiagnosticError(category)
        data = response.json()
        choices = data['choices']
        if len(choices) != 1 or choices[0].get('finish_reason') != 'stop':
            raise JudgeDiagnosticError('judge_incomplete')
        message = choices[0]['message']
        text = message.get('content')
        if message.get('refusal') or message.get('tool_calls') or not isinstance(text,str) or not text.strip():
            raise JudgeDiagnosticError('judge_missing_text')
        match = re.search(r"\{.*\}", text, re.S)
        parsed = json.loads(match.group(0)) if match else None
        if not isinstance(parsed,dict) or not all(isinstance(parsed.get(k),str) and parsed[k].strip() for k in ("family","version")):
            raise JudgeDiagnosticError('judge_invalid_json')
        return text
    except httpx.TimeoutException:
        raise JudgeDiagnosticError('judge_timeout') from None
    except httpx.RequestError:
        raise JudgeDiagnosticError('judge_connection') from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise JudgeDiagnosticError('judge_invalid_response') from None
    finally:
        if owned:
            client.close()

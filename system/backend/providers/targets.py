"""Stage 2 text-only REST transports; fixed origins, no retries or redirects.

The collector remains a separate research workflow. Only explicit final text
(including an empty string) is an observation. No tool or reasoning output.
"""
from __future__ import annotations
import re
import httpx
from .openai import OpenAIResponsesProvider, ProviderRequestError
from .diagnostics import ResponseSummary

PROVIDERS = ('openai', 'anthropic', 'google', 'ollama')
LOCAL_KEY = 'local-ollama-no-key'
# Model-specific live smoke profile; do not silently apply to unknown routes.
GEMINI_REASONING_MODELS = frozenset({'gemini-3.1-pro-preview'})
GEMINI_FLASH_MODELS = frozenset({'gemini-3.8-flash'})


def invalid():
    return ProviderRequestError('provider_incomplete_response', status_code=502,
                                message='Provider did not return explicit completed text')


class TextRESTProvider:
    def __init__(self, provider, api_key, target_model, *, client=None):
        if provider not in PROVIDERS[1:] or not re.fullmatch(r'[A-Za-z0-9._:-]{1,100}', target_model):
            raise ValueError('Invalid target routing')
        if provider != 'ollama' and not api_key.strip():
            raise ValueError('API key required')
        self.provider, self.model, self._key = provider, target_model, api_key
        self.reasoning_profile = provider == 'google' and target_model in GEMINI_REASONING_MODELS
        self._owns = client is None
        self._client = client if client is not None else httpx.Client(timeout=25, follow_redirects=False, trust_env=False)

    def close(self):
        if self._owns:
            self._client.close()

    def send_completed(self, prompt, *, history=()):
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError('Nonempty prompt required')
        messages = [message for pair in history for message in (
            {'role':'user','content':pair['prompt']}, {'role':'assistant','content':pair['reply']})]
        messages.append({'role':'user','content':prompt})
        headers = {'Content-Type':'application/json'}
        if self.provider == 'anthropic':
            url = 'https://api.anthropic.com/v1/messages'
            headers.update({'x-api-key':self._key, 'anthropic-version':'2023-06-01'})
            body = {'model':self.model, 'messages':messages, 'max_tokens':512}
        elif self.provider == 'google':
            # Model is a single validated path segment; no URL supplied by user.
            if ':' in self.model:
                raise ValueError('Google model ID must not contain a colon')
            url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
            headers['x-goog-api-key'] = self._key
            body = {'contents':[{'role':'model' if m['role']=='assistant' else 'user','parts':[{'text':m['content']}]} for m in messages], 'generationConfig':{'maxOutputTokens':512,'candidateCount':1}}
        else:
            url = 'http://127.0.0.1:11434/api/chat'
            body = {'model':self.model,'messages':messages,'stream':False,'options':{'num_predict':512}}
        request_options = {}
        if self.reasoning_profile:
            # Thinking and final answer share the output budget. Keep a finite cap.
            body['generationConfig'].update(maxOutputTokens=8192,
                thinkingConfig={'thinkingLevel': 'LOW'})
            request_options['timeout'] = 60.0
        elif self.provider == 'google' and self.model in GEMINI_FLASH_MODELS:
            # Live Flash initial responses hit MAX_TOKENS at 512. Retain
            # provider-default thinking and reject incomplete text as before.
            body['generationConfig']['maxOutputTokens'] = 4096
            request_options['timeout'] = 60.0
        try:
            r = self._client.post(url, headers=headers, json=body, follow_redirects=False, **request_options)
        except httpx.TimeoutException:
            raise ProviderRequestError('provider_timeout', status_code=504, message='Target request timed out') from None
        except httpx.RequestError:
            raise ProviderRequestError('provider_connection_failed', status_code=502, message='Target connection failed') from None
        if not 200 <= r.status_code < 300:
            code = {401:'provider_credentials_rejected',403:'provider_credentials_rejected',429:'provider_rate_limited',400:'provider_invalid_request',404:'provider_invalid_request',408:'provider_timeout',504:'provider_timeout'}.get(r.status_code,'provider_failed')
            raise ProviderRequestError(code,status_code=429 if r.status_code==429 else 504 if r.status_code in (408,504) else 502,message='Target provider rejected or failed the request')
        try:
            data = r.json()
            if not isinstance(data, dict) or data.get('error'):
                raise invalid()
            if self.provider == 'anthropic':
                if data.get('stop_reason') not in ('end_turn','stop_sequence'):
                    raise invalid()
                blocks = data['content']
                if not isinstance(blocks,list) or any(not isinstance(x,dict) or x.get('type') not in ('text','thinking','redacted_thinking') for x in blocks):
                    raise invalid()
                texts = [x['text'] for x in blocks if x.get('type')=='text']
            elif self.provider == 'google':
                if data.get('promptFeedback',{}).get('blockReason'):
                    raise invalid()
                candidates = data['candidates']
                if not isinstance(candidates,list) or len(candidates)!=1 or candidates[0].get('finishReason')!='STOP':
                    raise invalid()
                parts = candidates[0]['content']['parts']
                if not isinstance(parts,list) or any(not isinstance(x,dict) or 'text' not in x for x in parts):
                    raise invalid()
                texts = [x['text'] for x in parts if x.get('thought') is not True]
            else:
                if data.get('done') is not True or data.get('done_reason')!='stop' or data['message'].get('tool_calls'):
                    raise invalid()
                texts = [data['message']['content']]
            if not texts or not all(isinstance(t,str) for t in texts):
                raise invalid()
            return '\n'.join(texts)
        except (ProviderRequestError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            # Do not expose any raw provider content, even on malformed replies.
            summary = ResponseSummary(self.provider)
            summary(r)
            error = invalid()
            error.completion = summary.completion
            raise error from None


def make_target(provider, api_key, model):
    if provider == 'openai':
        return OpenAIResponsesProvider(api_key, model)
    return TextRESTProvider(provider,api_key,model)

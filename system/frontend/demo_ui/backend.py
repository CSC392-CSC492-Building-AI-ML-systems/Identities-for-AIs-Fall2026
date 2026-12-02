"""Local HTTP bridge. Never redirect, retry POSTs, expose raw HTTP bodies or persist keys."""
from __future__ import annotations
import re
import httpx
from pydantic import ValidationError
from system.backend.schemas import CreateLiveJobResponse, LiveJobStatusResponse, DeploymentJobsResponse
from system.backend.history_schemas import DeploymentCreate, ManualBaselineCreate
from system.frontend.demo_ui.history import (Baseline, CardView, Deployment, DeploymentList, History, ReviewedChanges)

BASE_URL = 'http://127.0.0.1:8000'
JOBS = '/api/v1/fingerprint/live-jobs'
MODE = 'live_stage2_review'

class DemoAPIError(RuntimeError):
    pass

class DemoAPI:
    def __init__(self, *, transport=None):
        self.transport = transport  # test injection only; URL never user-controlled

    def _request(self, method, path, token=None, payload=None, *, expected=None):
        headers = {'Authorization':f'Bearer {token}'} if token else {}
        try:
            with httpx.Client(base_url=BASE_URL, timeout=15, trust_env=False,
                              follow_redirects=False, transport=self.transport) as client:
                response = client.request(method, path, headers=headers, json=payload)
        except (httpx.RequestError, ValueError):
            raise DemoAPIError('Local API request failed. Check the API terminal. A submitted job may still exist; do not automatically resubmit.') from None
        expected = expected if expected is not None else (202 if method == 'POST' else 200)
        if response.status_code != expected:
            hint = {400:'Review the selected settings and request format.',401:'Check the local bearer token.',403:'Check your local access permissions.',404:'The requested resource is unavailable or not owned by this token.',409:'Refresh the current configuration before retrying.',422:'Review the request fields and settings.',503:'Check API configuration and the encryption key.'}.get(response.status_code,'Check the local API terminal.')
            raise DemoAPIError(f'Local API returned HTTP {response.status_code}. {hint} Details omitted.')
        try:
            return response.json()
        except ValueError:
            raise DemoAPIError('Local API returned invalid JSON.') from None

    def capabilities(self):
        data = self._request('GET','/api/v1/capabilities')
        if not isinstance(data, dict):
            raise DemoAPIError('Invalid capabilities response.')
        return {k:data.get(k) is True for k in ('live_jobs_available','stage2_review_jobs_supported')}

    def submit(self, *, token, api_key, prompt, routing_id=None, deployment_id=None, allow_live_judge=False, provider="openai", include_chat_turn=False, expected_model_id=None, conversation_history=None, fingerprint_profile=None):
        key_ok = provider == 'ollama' or (isinstance(api_key, str) and api_key.strip())
        if not all(isinstance(v,str) and v.strip() for v in (token,prompt)) or not key_ok or len(prompt)>8000:
            raise DemoAPIError('Provide a local token, target key (not needed for Ollama) and prompt (maximum 8000 characters).')
        if bool(routing_id) == bool(deployment_id):
            raise DemoAPIError('Provide one routing ID or one owned deployment ID.')
        if type(allow_live_judge) is not bool:
            raise DemoAPIError('Invalid judge consent.')
        if conversation_history and not include_chat_turn:
            raise DemoAPIError('Conversation history requires chat mode.')
        payload={'mode':MODE,'provider':provider,'prompt_text':prompt,
                 'use_stage1':False,'allow_live_judge':allow_live_judge}
        if isinstance(api_key, str) and api_key.strip(): payload['api_key'] = api_key
        if fingerprint_profile is not None: payload['fingerprint_profile'] = fingerprint_profile
        payload.update({'target_model':routing_id} if routing_id else {'deployment_id':deployment_id})
        if include_chat_turn:
            payload['include_chat_turn'] = True
            if conversation_history: payload['conversation_history'] = conversation_history
            if expected_model_id is not None: payload['expected_model_id'] = expected_model_id
        try:
            result=CreateLiveJobResponse.model_validate(self._request('POST',JOBS,token,payload))
        except ValidationError:
            raise DemoAPIError('Invalid job submission response. A job may already exist.') from None
        if result.mode != MODE:
            raise DemoAPIError('Unexpected job mode. Do not automatically resubmit.')
        return result.model_dump(mode='json')

    def poll(self, job_id, token):
        if not isinstance(job_id,str) or not re.fullmatch(r'[A-Za-z0-9-]{1,100}',job_id) or not token:
            raise DemoAPIError('Provide a valid job ID and local token.')
        try:
            job=LiveJobStatusResponse.model_validate(self._request('GET',f'{JOBS}/{job_id}',token))
        except ValidationError:
            raise DemoAPIError('Invalid job status response.') from None
        if job.mode != MODE or job.job_id != job_id:
            raise DemoAPIError('Unexpected job identity or mode.')
        view = job.model_dump(mode='json', exclude={'result'})
        view['result'] = None
        if job.result:
            r=job.result
            if r.mode!=MODE or r.stage1_enabled or r.model_id is not None or r.ui_result is None:
                raise DemoAPIError('Unexpected result contract; no identity will be displayed.')
            # Discard raw research report; only UI projection and query IDs are needed.
            view['result']={'status':r.status,'target_queries':r.target_queries,
                            'ui_result':r.ui_result.model_dump(mode='json')}
        if job.status=='completed' and view['result'] is None:
            raise DemoAPIError('Completed job has no result.')
        return view

    @staticmethod
    def _segment(value):
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,99}', value):
            raise DemoAPIError('Invalid model or deployment identifier.')
        return value

    def _typed(self, schema, method, path, token, payload=None, *, expected=None):
        if not isinstance(token, str) or not token.strip():
            raise DemoAPIError('Provide the local development token.')
        try:
            return schema.model_validate(self._request(method, path, token, payload, expected=expected)).model_dump(mode='json')
        except ValidationError:
            raise DemoAPIError('Invalid local API response. If you submitted a write, refresh before retrying.') from None

    def list_deployments(self, token):
        return self._typed(DeploymentList, 'GET', '/api/v1/deployments', token)['deployments']

    def create_deployment(self, token, *, label, routing_id, provider="openai"):
        try:
            body = DeploymentCreate(label=label, requested_model_id=routing_id, provider=provider)
        except ValidationError:
            raise DemoAPIError('Provide a nonblank deployment label and valid provider routing ID.') from None
        return self._typed(Deployment, 'POST', '/api/v1/deployments', token, body.model_dump(), expected=201)

    def deployment(self, deployment_id, token):
        data = self._typed(Deployment, 'GET', f'/api/v1/deployments/{self._segment(deployment_id)}', token)
        if data['id'] != deployment_id:
            raise DemoAPIError('Unexpected deployment identity.')
        return data

    def record_baseline(self, deployment_id, token, *, model_id, review_note, acknowledge):
        if acknowledge is not True:
            raise DemoAPIError('Explicit manual review is required.')
        try:
            body = ManualBaselineCreate(model_id=self._segment(model_id), review_note=review_note, acknowledge_manual_review=True)
        except ValidationError:
            raise DemoAPIError('Provide a catalog identity and review evidence (10–500 characters).') from None
        return self._typed(Baseline, 'POST', f'/api/v1/deployments/{self._segment(deployment_id)}/baselines', token, body.model_dump(), expected=201)

    def _deployment_read(self, schema, deployment_id, token, suffix):
        data = self._typed(schema, 'GET', f'/api/v1/deployments/{self._segment(deployment_id)}/{suffix}', token)
        if data['deployment_id'] != deployment_id:
            raise DemoAPIError('Unexpected deployment identity.')
        return data

    def history(self, deployment_id, token):
        return self._deployment_read(History, deployment_id, token, 'history')['history']

    def changes(self, deployment_id, token):
        return self._deployment_read(ReviewedChanges, deployment_id, token, 'changes')

    def deployment_jobs(self, deployment_id, token):
        return self._deployment_read(DeploymentJobsResponse, deployment_id, token, 'jobs')['jobs']

    def model_card(self, model_id, token):
        data = self._typed(CardView, 'GET', f'/api/v1/models/{self._segment(model_id)}/card', token)
        if data['model_id'] != model_id:
            raise DemoAPIError('Unexpected card identity.')
        return data

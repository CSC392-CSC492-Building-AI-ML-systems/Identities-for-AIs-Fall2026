"""Actual replay inference + frontend HTTP client against isolated backend, no paid calls."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from system.backend.app import create_app
from system.backend.history_store import HistoryStore
from system.backend.jobs.live_store import SqliteLiveJobStore
from system.backend.jobs.live_runner import LiveJobWorker
from system.backend.security.crypto import LiveCrypto, FileSecretVault
from system.backend.security.auth import LocalTokenAuth
from system.backend.services.analysis import make_mock_gateway
from system.backend.services.stage2 import make_stage2_gateway
from system.backend.services.replay import load_demo_traces, analyze_demo
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError

TOKEN='test-token-'*8
OTHER='other-token-'*8
KEY='test-provider-key-not-real'

class FrontendIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces=load_demo_traces()
        cls.trace=next(t for t in cls.traces if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)

    def test_all_complete_panels(self):
        self.assertEqual(len(self.traces),408)
        self.assertEqual(len({t['model_id'] for t in self.traces}),17)
        self.assertEqual(len({(t['model_id'],t['persona_id'],t['sample_index']) for t in self.traces}),408)
        self.assertTrue(all(len(t['answers'])==6 and len(set(t['record_ids'].values()))==6 for t in self.traces))

    def test_real_offline_rf(self):
        result=analyze_demo(self.trace)
        self.assertEqual(result['target_api_calls'],0)
        self.assertEqual(result['replay_queries'],7)
        view=result['ui_result'];self.assertIsNone(view['identification']['accepted_model_id'])
        self.assertEqual(view['method_candidates'][1]['status'],'mock_judge')
        self.assertEqual(view['method_candidates'][2]['candidate_model_id'],'claude-haiku-4.5')
        self.assertEqual(view['method_candidates'][2]['score'],0.35)

    def test_real_blank_rf(self):
        trace=next(t for t in self.traces if any(not t['answers'][p].strip() for p in ('I2','LM-01','LM-05','LM-06','I1')))
        r=analyze_demo(trace)
        self.assertTrue(r['blank_probe_ids'])
        self.assertEqual(r['replay_queries'],7)
        self.assertEqual(r['ui_result']['method_candidates'][2]['status'],'candidate')

    def test_incomplete_replay_rejected(self):
        with self.assertRaises(ValueError):analyze_demo({**self.trace,'answers':{}})

    def test_http_client_actual_worker(self):
        calls=[]
        class Provider:
            def send_prompt(self,prompt):
                calls.append(prompt);return answers.get(prompt,'Synthetic initial reply.')
            def close(self): pass
        gateway=make_stage2_gateway(provider_factory=lambda key,model:Provider())
        answers={p.prompt_text:self.trace['answers'][p.probe_id] for p in gateway.workflow.pipeline.stage2.identifiers[0].required_probes()}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);store=SqliteLiveJobStore(LiveCrypto(Fernet.generate_key()),root/'jobs.sqlite3')
            vault=FileSecretVault(store.crypto,root/'vault');history=HistoryStore(store.path)
            auth=LocalTokenAuth({u:hashlib.sha256(t.encode()).hexdigest() for u,t in [('alice',TOKEN),('bob',OTHER)]})
            with TestClient(create_app(make_mock_gateway(),token_auth=auth,live_job_store=store,secret_vault=vault,history_store=history)) as testclient:
                def route(req):
                    r=testclient.request(req.method,req.url.raw_path.decode(),headers=dict(req.headers),content=req.content)
                    return httpx.Response(r.status_code,content=r.content,headers=r.headers)
                api=DemoAPI(transport=httpx.MockTransport(route))
                self.assertTrue(all(api.capabilities().values()))
                queued=api.submit(token=TOKEN,api_key=KEY,prompt='Test prompt',routing_id='not-ground-truth')
                job=queued['job_id'];self.assertEqual(api.poll(job,TOKEN)['status'],'queued')
                with self.assertRaises(DemoAPIError):api.poll(job,OTHER)
                self.assertEqual(LiveJobWorker(store,vault,gateway,mode='live_stage2_review').run_once(),job)
                result=api.poll(job,TOKEN);self.assertEqual(result['status'],'completed')
                self.assertEqual(result['result']['ui_result']['method_candidates'][2]['candidate_model_id'],'claude-haiku-4.5')
                self.assertEqual(len(calls),7);self.assertNotIn(KEY,str(result));self.assertNotIn('report',result['result'])
                self.assertIsNone(result['result']['ui_result']['identification']['accepted_model_id'])

    def test_submission_error_redacts_body_and_never_retries(self):
        calls=[]
        def handle(req):
            calls.append(req);return httpx.Response(422,json={'detail':KEY})
        api=DemoAPI(transport=httpx.MockTransport(handle))
        with self.assertRaises(DemoAPIError) as err:api.submit(token=TOKEN,api_key=KEY,prompt='test',routing_id='route')
        self.assertNotIn(KEY,str(err.exception));self.assertEqual(len(calls),1)
        self.assertEqual(json.loads(calls[0].content)['mode'],'live_stage2_review')
        self.assertFalse(json.loads(calls[0].content)['use_stage1'])

    def test_no_redirect(self):
        calls=[]
        def handle(req):calls.append(req);return httpx.Response(302,headers={'Location':'https://example.com'})
        with self.assertRaises(DemoAPIError):DemoAPI(transport=httpx.MockTransport(handle)).submit(token=TOKEN,api_key=KEY,prompt='test',routing_id='route')
        self.assertEqual(len(calls),1)

    def test_invalid_job_id_or_target_not_sent(self):
        api=DemoAPI(transport=httpx.MockTransport(lambda req:self.fail('Unexpected HTTP call')))
        with self.assertRaises(DemoAPIError):api.poll('../../health',TOKEN)
        with self.assertRaises(DemoAPIError):api.submit(token=TOKEN,api_key=KEY,prompt='test',routing_id='r',deployment_id='d')

if __name__=='__main__':unittest.main()

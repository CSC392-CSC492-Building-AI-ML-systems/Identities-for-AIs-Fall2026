"""F4: real HTTP routes and SQLite history, using a local in-process transport."""
import hashlib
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
from system.backend.services.replay import load_demo_traces, ROOT
from system.fingerprinting.model_catalog import ModelCatalog
from system.backend.cards_repository import RepositoryCards
from unittest.mock import patch
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError
from system.frontend.demo_ui.history import candidate_relation, candidate_ids, local_card

A='test-token-A'*8
B='test-token-B'*8

class F4Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.store=SqliteLiveJobStore(LiveCrypto(Fernet.generate_key()),root/'jobs.sqlite3')
        self.vault=FileSecretVault(self.store.crypto,root/'vault')
        self.history=HistoryStore(self.store.path)
        auth=LocalTokenAuth({u:hashlib.sha256(t.encode()).hexdigest() for u,t in [('alice',A),('bob',B)]})
        self.client=TestClient(create_app(make_mock_gateway(), token_auth=auth, live_job_store=self.store,secret_vault=self.vault,history_store=self.history))
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.calls=[]
        def route(req):
            self.calls.append((req.method,req.url.path))
            r=self.client.request(req.method,req.url.raw_path.decode(),headers=dict(req.headers),content=req.content)
            return httpx.Response(r.status_code,content=r.content,headers=r.headers)
        self.api=DemoAPI(transport=httpx.MockTransport(route))

    def new(self):return self.api.create_deployment(A,label='Demo deployment',routing_id='stable-route')['id']
    def baseline(self,dep,mid):return self.api.record_baseline(dep,A,model_id=mid,review_note='Reviewed independent deployment evidence',acknowledge=True)

    def test_registration_and_isolation(self):
        dep=self.new()
        self.assertEqual(self.api.list_deployments(B),[])
        self.assertEqual(self.api.list_deployments(A)[0]['id'],dep)
        self.assertIsNone(self.api.deployment(dep,A)['baseline'])
        for fn in (self.api.deployment,self.api.history,self.api.changes,self.api.deployment_jobs):
            with self.assertRaises(DemoAPIError):fn(dep,B)
        with self.assertRaises(DemoAPIError):self.api.record_baseline(dep,B,model_id='llama3.1-8b',review_note='Independent evidence',acknowledge=True)
        self.assertEqual(self.api.history(dep,A),[])

    def test_manual_history_real_cards(self):
        dep=self.new();self.assertEqual(self.api.changes(dep,A)['status'],'no_baseline')
        first=self.baseline(dep,'llama3.1-8b');self.assertEqual(first['revision'],1)
        self.assertEqual(self.api.changes(dep,A)['status'],'no_previous_baseline')
        second=self.baseline(dep,'qwen3-8b');self.assertEqual(second['revision'],2)
        history=self.api.history(dep,A);self.assertEqual(history,[first,second])
        changes=self.api.changes(dep,A);self.assertTrue(changes['identity_change']);self.assertTrue(changes['family_change'])
        self.assertEqual(changes['card_comparison']['status'],'compared');self.assertTrue(changes['card_comparison']['changes'])
        self.assertEqual(changes['evidence_status'],'manual_reviewed_history_only')
        self.assertEqual(self.api.deployment(dep,A)['baseline'],second)

    def test_missing_card_not_invented(self):
        real_get=RepositoryCards.get
        with patch.object(RepositoryCards,'get',lambda s,m: None if m=='gpt-6.1-terra' else real_get(s,m)):
            dep=self.new();first=self.baseline(dep,'gpt-6.1-terra');self.assertIsNone(first['card_snapshot'])
            self.baseline(dep,'llama3.1-8b');self.assertEqual(self.api.changes(dep,A)['card_comparison']['status'],'card_unavailable')
            self.assertEqual(self.api.model_card('gpt-6.1-terra',A)['status'],'unavailable')

    def test_no_write_without_review(self):
        dep=self.new();before=len(self.calls)
        for ack,note in [(False,'External evidence'),(True,'short')]:
            with self.assertRaises(DemoAPIError):self.api.record_baseline(dep,A,model_id='llama3.1-8b',review_note=note,acknowledge=ack)
        self.assertEqual(len(self.calls),before)
        self.assertEqual(self.api.history(dep,A),[])

    def test_path_injection_and_wrong_card_response(self):
        before=len(self.calls)
        with self.assertRaises(DemoAPIError):self.api.model_card('../health',A)
        with self.assertRaises(DemoAPIError):self.api.history('a/b',A)
        self.assertEqual(len(self.calls),before)
        bad=DemoAPI(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'model_id':'wrong','status':'unavailable','card':None})))
        with self.assertRaises(DemoAPIError):bad.model_card('llama3.1-8b',A)

    def test_offline_card_matches_authoritative_endpoint(self):
        catalog=ModelCatalog.from_file(ROOT/'catalog/models.json')
        for mid in ('llama3.1-8b','gpt-6.1-terra'):
            self.assertEqual(local_card(mid,catalog=catalog),self.api.model_card(mid,A))
        with self.assertRaises(ValueError):local_card('not-in-catalog',catalog=catalog)

    def test_candidate_evidence_never_promotes(self):
        view={'baseline':{'model_id':'a'},'method_candidates':[{'status':'mock_judge','candidate_model_id':'a'},{'status':'candidate','candidate_model_id':'b'}]}
        self.assertEqual(candidate_ids(view),['b']);self.assertEqual(candidate_relation(view),'potential_mismatch')
        view['method_candidates'].append({'status':'candidate','candidate_model_id':'a'})
        self.assertEqual(candidate_relation(view),'disagreement')
        view['method_candidates']=view['method_candidates'][:1]
        self.assertEqual(candidate_relation(view),'insufficient_evidence')
        view['method_candidates']=[{'status':'candidate','candidate_model_id':'a'}]
        self.assertEqual(candidate_relation(view),'matches_baseline')
        view['baseline']=None;self.assertEqual(candidate_relation(view),'insufficient_evidence')

    def test_linked_real_rf_worker_pins_baseline_without_auto_update(self):
        dep=self.new();first=self.baseline(dep,'llama3.1-8b')
        trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
        calls=[]
        class Provider:
            def send_prompt(self,prompt):calls.append(prompt);return answers.get(prompt,'Synthetic initial reply.')
            def close(self):pass
        gateway=make_stage2_gateway(provider_factory=lambda key,model:Provider())
        answers={p.prompt_text:trace['answers'][p.probe_id] for p in gateway.workflow.pipeline.stage2.identifiers[0].required_probes()}
        job=self.api.submit(token=A,api_key='test-key-not-real',prompt='test',deployment_id=dep)['job_id']
        second=self.baseline(dep,'qwen3-8b')
        self.assertEqual(LiveJobWorker(self.store,self.vault,gateway,mode='live_stage2_review').run_once(),job)
        result=self.api.poll(job,A);self.assertEqual(result['status'],'completed');view=result['result']['ui_result']
        self.assertEqual(view['baseline']['id'],first['id']);self.assertIsNone(view['identification']['accepted_model_id'])
        self.assertEqual(candidate_ids(view),['claude-haiku-4.5']);self.assertEqual(candidate_relation(view),'potential_mismatch')
        self.assertEqual(self.api.history(dep,A),[first,second]);self.assertEqual(len(calls),7)
        self.assertEqual(self.api.deployment_jobs(dep,A)[0]['baseline_revision'],1)
        self.assertEqual(self.api.deployment_jobs(dep,A)[0]['job_id'],job)

if __name__=='__main__':unittest.main()

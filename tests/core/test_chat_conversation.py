"""Multi-turn request and progressive reply integration; no external requests."""
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import httpx
from tests.core import test_frontend_deployments as f4
from tests.core import test_frontend_f5 as f5
from system.backend.services.stage2 import make_stage2_gateway
from system.backend.jobs.live_runner import LiveJobWorker
from system.backend.services.replay import load_demo_traces
from system.backend.providers.openai import OpenAIResponsesProvider
from system.backend.providers.targets import TextRESTProvider
from system.frontend.demo_ui.backend import DemoAPIError
from system.frontend.demo_ui.conversation import bounded_history, connection_scope
from system.backend.jobs.store import JobStateError

HISTORY=[{'prompt':'My favorite number is 37.','reply':'I will remember that.'}]
PROMPT='What is my favorite number?'
REPLY='Your favorite number is 37.'

class ConversationHTTPTests(f4.F4Tests):
    def submit(self, history=HISTORY, **kwargs):
        return self.api.submit(token=f4.A,api_key='fake',prompt=PROMPT,routing_id='stable-route',include_chat_turn=True,expected_model_id='claude-haiku-4.5',conversation_history=history,**kwargs)['job_id']

    def test_context_only_initial_and_early_reply_real_rf(self):
        trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
        calls=[]; seen=[]
        job=self.submit()
        def handler(req):
            body=json.loads(req.content); calls.append(body['input'])
            if len(calls)==1:
                self.assertEqual(body['input'],[{'role':'user','content':HISTORY[0]['prompt']},{'role':'assistant','content':HISTORY[0]['reply']},{'role':'user','content':PROMPT}])
                self.assertIsNone(self.api.poll(job,f4.A)['partial_chat_turn'])
                return httpx.Response(200,json=f5.response('openai',REPLY))
            running=self.api.poll(job,f4.A)
            self.assertEqual(running['status'],'running');self.assertIsNone(running['result'])
            partial=running['partial_chat_turn']; seen.append(partial['reply'])
            self.assertEqual(partial['reply'],REPLY); self.assertEqual(partial['expected']['model_id'],'claude-haiku-4.5'); self.assertEqual(partial['candidates'],[])
            with self.assertRaises(DemoAPIError): self.api.poll(job,f4.B)
            self.assertIsInstance(body['input'],str)
            self.assertNotIn(HISTORY[0]['prompt'],body['input'])
            return httpx.Response(200,json=f5.response('openai',answers[body['input']]))
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            gateway=make_stage2_gateway(provider_factory=lambda key,model:OpenAIResponsesProvider(key,model,client=client))
            answers={p.prompt_text:trace['answers'][p.probe_id] for p in gateway.workflow.pipeline.stage2.identifiers[0].required_probes()}
            self.assertEqual(LiveJobWorker(self.store,self.vault,gateway,mode='live_stage2_review').run_once(),job)
        final=self.api.poll(job,f4.A)
        self.assertEqual(final['status'],'completed'); self.assertIsNone(final['partial_chat_turn'])
        self.assertEqual(final['result']['ui_result']['chat_turn']['reply'],REPLY)
        self.assertEqual(final['result']['ui_result']['chat_turn']['relation'],'no_mismatch_detected')
        self.assertEqual(len(calls),7); self.assertEqual(seen,[REPLY]*6)
        self.assertNotIn(REPLY.encode(),self.store.path.read_bytes());self.assertNotIn(HISTORY[0]['prompt'].encode(),self.store.path.read_bytes())

    def test_reply_survives_unexpected_pipeline_failure(self):
        job=self.submit(history=[])
        class Target:
            def send_completed(self,prompt): return REPLY
        gateway=make_stage2_gateway(provider_factory=lambda key,model:Target())
        with patch.object(gateway.workflow.pipeline,'run',side_effect=RuntimeError('private failure')):
            LiveJobWorker(self.store,self.vault,gateway,mode='live_stage2_review').run_once()
        status=self.api.poll(job,f4.A)
        self.assertEqual(status['status'],'failed');self.assertEqual(status['error_code'],'ANALYSIS_FAILED')
        self.assertEqual(status['partial_chat_turn']['reply'],REPLY);self.assertIsNone(status['result'])
        with self.assertRaises(DemoAPIError):self.api.poll(job,f4.B)

    def test_invalid_context_rejected_before_vault(self):
        for history in ([HISTORY[0]]*5,[{'prompt':'q','reply':'a','role':'system'}], [{'prompt':' ','reply':'a'}], [{'prompt':'q','reply':'a'*24000}]):
            with self.subTest(history_length=len(history)),self.assertRaises(DemoAPIError): self.submit(history)
        # Legacy requests cannot attach history, including through direct HTTP.
        raw={'prompt_text':'q','target_model':'stable-route','api_key':'fake','conversation_history':HISTORY}
        r=self.client.post('/api/v1/fingerprint/live-jobs',json=raw,headers={'Authorization':f'Bearer {f4.A}'})
        self.assertEqual(r.status_code,422)
        with self.store._connect() as con:self.assertEqual(con.execute('select count(*) from fingerprint_live_jobs').fetchone()[0],0)
        self.assertEqual(list(self.vault.folder.glob('*.secret')),[])

    def test_partial_worker_isolation(self):
        job=self.submit(history=[]);self.store.claim_next('owner-worker',mode='live_stage2_review')
        with self.assertRaises(JobStateError):self.store.publish_initial(job,'other-worker',{'reply':REPLY})
        self.assertIsNone(self.api.poll(job,f4.A)['partial_chat_turn'])

class TransportHistoryTests(unittest.TestCase):
    def test_all_native_formats_and_stateless_next_request(self):
        for provider in ('openai','anthropic','google','ollama'):
            calls=[]
            def handler(req):
                calls.append(json.loads(req.content));return httpx.Response(200,json=f5.response(provider,REPLY))
            with self.subTest(provider=provider),httpx.Client(transport=httpx.MockTransport(handler)) as client:
                target=f5.target(provider,client)
                self.assertEqual(target.send_completed(PROMPT,history=HISTORY),REPLY)
                self.assertEqual(target.send_completed('stateless probe'),REPLY)
                if provider=='google':
                    self.assertEqual([m['role'] for m in calls[0]['contents']],['user','model','user'])
                    self.assertEqual([m['parts'][0]['text'] for m in calls[0]['contents']],[HISTORY[0]['prompt'],HISTORY[0]['reply'],PROMPT])
                    self.assertEqual(calls[1]['contents'],[{'role':'user','parts':[{'text':'stateless probe'}]}])
                elif provider=='openai':
                    self.assertEqual([m['role'] for m in calls[0]['input']],['user','assistant','user']);self.assertEqual(calls[1]['input'],'stateless probe')
                else:
                    self.assertEqual([m['role'] for m in calls[0]['messages']],['user','assistant','user']);self.assertEqual(calls[1]['messages'],[{'role':'user','content':'stateless probe'}])
                self.assertNotIn('37',json.dumps(calls[1]))
    def test_context_budget_and_scope(self):
        pairs=[{'prompt':str(i),'reply':'a'*6000} for i in range(5)]
        self.assertEqual([t['prompt'] for t in bounded_history(pairs)],['2','3','4'])
        self.assertEqual(bounded_history(pairs+[{'prompt':'q','reply':None}]),[])
        self.assertEqual(bounded_history([{'prompt':'q','reply':''}]),[{'prompt':'q','reply':''}])
        original=connection_scope('google','route','model',1,'key','linked')
        for args in [('google','new','model',1,'key','linked'),('google','route','model',2,'key','linked'),('google','route','model',1,'key2','linked'),('google','route','other',1,'key','linked')]:
            self.assertNotEqual(original,connection_scope(*args))

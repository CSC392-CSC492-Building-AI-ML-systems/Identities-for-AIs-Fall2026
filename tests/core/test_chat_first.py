"""Answer-first HTTP and worker integration, real RF, no external calls."""
import unittest
from types import SimpleNamespace
from tests.core import test_frontend_deployments as f4
from system.backend.chat_results import build_chat_turn
from system.backend.cards_repository import RepositoryCards
from system.backend.services.stage2 import make_stage2_gateway
from system.backend.jobs.live_runner import LiveJobWorker
from system.backend.services.replay import load_demo_traces, ROOT
from system.backend.providers.openai import ProviderRequestError
from system.frontend.demo_ui.backend import DemoAPIError
from system.fingerprinting.model_catalog import ModelCatalog
from system.fingerprinting.adapters.harness_diagnostics import public_diagnostics, sanitize

class ChatTests(f4.F4Tests):
    def run_chat(self, expected=None, dep=None, fail_probes=False, opt=True):
        trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
        calls=[]
        class Provider:
            def send_prompt(self,prompt):
                calls.append(prompt)
                if prompt=='Question for chat': return 'Original answer verbatim.'
                if fail_probes: raise ProviderRequestError('provider_rate_limited',status_code=429,message='Sanitized failure')
                return answers[prompt]
            def close(self): pass
        gateway=make_stage2_gateway(provider_factory=lambda key,model:Provider())
        answers={p.prompt_text:trace['answers'][p.probe_id] for p in gateway.workflow.pipeline.stage2.identifiers[0].required_probes()}
        job=self.api.submit(token=f4.A,api_key='test-key-not-real',prompt='Question for chat',routing_id=None if dep else 'stable-route',deployment_id=dep,include_chat_turn=opt,expected_model_id=expected)['job_id']
        self.assertEqual(LiveJobWorker(self.store,self.vault,gateway,mode='live_stage2_review').run_once(),job)
        result=self.api.poll(job,f4.A)
        self.assertEqual(result['status'],'completed');view=result['result']['ui_result']
        self.assertIsNone(view['identification']['accepted_model_id'])
        self.assertFalse(view['evidence']['baseline_auto_updated'])
        with self.assertRaises(DemoAPIError):self.api.poll(job,f4.B)
        self.assertEqual(len(calls),3 if fail_probes else 7)
        self.assertEqual(len(calls),len(set(calls)))
        self.assertNotIn(b'Original answer verbatim.',self.store.path.read_bytes())
        return view
    def test_chat_match(self):
        t=self.run_chat('claude-haiku-4.5')['chat_turn']
        self.assertEqual(t['reply'],'Original answer verbatim.')
        self.assertEqual(t['prompt'],'Question for chat')
        self.assertEqual(t['relation'],'no_mismatch_detected')
        self.assertEqual(t['expected']['card']['model_key'],'claude-haiku-4.5')
        self.assertEqual(t['candidates'][0]['card'],t['expected']['card'])
    def test_chat_mismatch(self):
        t=self.run_chat('llama3.1-8b')['chat_turn']
        self.assertEqual(t['relation'],'potential_mismatch')
        self.assertEqual(t['candidates'][0]['model_id'],'claude-haiku-4.5')
        self.assertEqual(t['candidates'][0]['comparison']['status'],'compared')
        self.assertTrue(t['candidates'][0]['comparison']['changes'])
    def test_chat_probe_failures_keep_answer(self):
        t=self.run_chat('llama3.1-8b',fail_probes=True)['chat_turn']
        self.assertEqual(t['reply'],'Original answer verbatim.')
        self.assertEqual(t['relation'],'insufficient_evidence')
        self.assertEqual(t['candidates'],[])
    def test_chat_linked_baseline(self):
        dep=self.new();before=self.baseline(dep,'llama3.1-8b')
        t=self.run_chat(dep=dep)['chat_turn']
        self.assertEqual(t['expected_source'],'reviewed_baseline')
        self.assertEqual(t['expected']['card'],before['card_snapshot'])
        self.assertEqual(self.api.history(dep,f4.A),[before])
    def test_legacy_no_chat(self):
        self.assertIsNone(self.run_chat(opt=False)['chat_turn'])
    def test_invalid_expectation(self):
        for mid in (None,'not-in-catalog'):
            with self.assertRaises(DemoAPIError):self.api.submit(token=f4.A,api_key='fake',prompt='question',routing_id='stable-route',include_chat_turn=True,expected_model_id=mid)

class ProjectionTests(unittest.TestCase):
    def test_disagreement_missing_card_blank(self):
        catalog=ModelCatalog.from_file(ROOT/'catalog/models.json')
        view={'method_candidates':[{'status':'candidate','candidate_model_id':m} for m in ('llama3.1-8b','gpt-6.1-terra')]}
        t=build_chat_turn(SimpleNamespace(initial_reply=''),view,'q',{'expected_model_id':'llama3.1-8b','expected_card':None,'expected_source':'user_expectation'},catalog,RepositoryCards())
        self.assertEqual(t['relation'],'disagreement');self.assertEqual(t['reply'],'');self.assertEqual(t['expected']['status'],'unavailable')
        self.assertEqual(t['candidates'][0]['comparison']['status'],'card_unavailable')
    def test_sanitized_diagnostics(self):
        result=sanitize({'judge_candidate_model_id':'unknown secret','fit_score':0.5,'misfits':['I1: length/blank','LM-01: secret text'],'rule':'secret text'}, {'llama3.1-8b'})
        self.assertIsNone(result['judge_candidate_model_id']);self.assertEqual(result['misfits'],[{'probe_id':'I1','checks':['length','blank']}]);self.assertEqual(result['rule'],'other_rule')
        self.assertEqual(public_diagnostics({'outcome':'error','reason':'HarnessExecutionError: Harness diagnostic: judge_incomplete'},set()),{'error_category':'judge_incomplete'})
        self.assertEqual(public_diagnostics({'outcome':'error','reason':'private secret'},set()),{'error_category':'method_error'})

    def test_offline_chat_demo(self):
        from system.backend.services.replay import analyze_demo
        trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
        r=analyze_demo(trace,expected_model_id='llama3.1-8b')
        self.assertEqual(r['target_api_calls'],0)
        self.assertEqual(r['ui_result']['chat_turn']['relation'],'potential_mismatch')
        self.assertEqual(r['ui_result']['chat_turn']['reply'],'This initial reply is synthetic.')

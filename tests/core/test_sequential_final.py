"""Final four-profile integration: real RF, simulated neural and judge inference."""
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tests.core import test_backend_stage2 as stage2
from system.backend.services.profiles import PROFILES, profile_snapshot, profile_path, make_worker_profile
from system.backend.services.stage2 import make_stage2_gateway, ROOT
from system.fingerprinting.adapters.harness import HarnessIdentifier, HarnessExecutionError
from system.fingerprinting.adapters.lora_panel import LoRAProbeIdentifier, verify_bundle
from system.fingerprinting.adapters.random_forest_panel import RandomForestPanelIdentifier
from system.fingerprinting.first_pass import apply, ORDER, THRESHOLDS
from system.fingerprinting.schemas import IdentificationResult
from system.fingerprinting.registry import ArtifactRegistry
from system.fingerprinting.model_catalog import ModelCatalog
from system.frontend.demo_ui.research_data import selected_first_pass, discover_reports
from system.tools import threshold_open_set as joshua

KNOWN = tuple(sorted(joshua.KNOWN))
A='claude-haiku-4.5'; B='gemini-3.8-flash'

def vector(candidate, score):
    return {m:score if m==candidate else (1-score)/(len(KNOWN)-1) for m in KNOWN}

def raw(method, candidate, score, **diag):
    if method=='harness':
        return IdentificationResult(method,'unknown',candidate_model_id=candidate,score=score,score_type='fit_score' if score is not None else None,diagnostics={'legacy_status':'Identified','judge_provider':'google',**diag})
    return IdentificationResult(method,'unknown',candidate_model_id=None,score=score,score_type='lora_mean_softmax' if method=='lora' else 'rf_panel_predict_proba',model_scores=vector(candidate,score),diagnostics=diag)

class PolicyTests(unittest.TestCase):
    def test_profile_allowlist_and_pins(self):
        self.assertEqual(set(PROFILES),{'sequential_v311','rf_v3','harness_v3','lora_v311'})
        self.assertEqual(tuple(profile_snapshot('sequential_v311')['manifests']),('random_forest/v3','harness/v3','lora/v311'))
        from system.fingerprinting.config import load_pipeline_config
        reg=ArtifactRegistry(ROOT,ModelCatalog.from_file(ROOT/'catalog/models.json'))
        cfg=load_pipeline_config(profile_path('sequential_v311'),reg)
        self.assertEqual(tuple(m.threshold for m in cfg.stage2.methods),THRESHOLDS)
        self.assertEqual(tuple(m.adapter for m in cfg.stage2.methods),ORDER)
        self.assertFalse(cfg.stage1.enabled)
        self.assertFalse(cfg.cards_enabled)

    def test_original_rule_parity_at_boundaries(self):
        import itertools
        for a,b,c in itertools.product((.44,.45,.46),(.84,.85,.86),(.64,.65,.66)):
            results=[raw('random_forest',A,a),raw('harness',B,b),raw('lora',A,c,unseen=True)]
            expected=joshua.fallback_decision({m:{'status':'candidate','candidate':k,'score':s} for m,k,s in zip(ORDER,(A,B,A),(a,b,c))},ORDER,dict(zip(ORDER,THRESHOLDS)))
            actual=joshua.REVIEW
            for i,result in enumerate(results):
                adjusted=apply(result,KNOWN,THRESHOLDS[i],i==2)
                self.assertIsNone(adjusted.accepted_model_id)
                if adjusted.diagnostics['sequence_decision']=='selected': actual=adjusted.candidate_model_id; break
                if adjusted.diagnostics['sequence_decision']=='unseen':actual=joshua.UNKNOWN
            self.assertEqual(actual,expected)

    def test_harness_invalid_mock_unknown_and_error(self):
        for diag in ({'legacy_status':'Needs review'}, {'legacy_status':'Unknown model','unseen':True},{'mock_judge':True}):
            res=apply(raw('harness',A,.99,**diag),KNOWN,.85,False)
            self.assertEqual(res.diagnostics['sequence_decision'],'handoff')
            self.assertFalse(res.diagnostics['unseen'])
        for res in [IdentificationResult('lora','error'),IdentificationResult('lora','unknown')]:
            adjusted=apply(res,KNOWN,.65,True)
            self.assertEqual(adjusted.diagnostics['sequence_decision'],'needs_review')
            self.assertFalse(adjusted.diagnostics['unseen'])

    def test_invalid_scores_do_not_create_unseen(self):
        res=replace(raw('lora',A,.64),model_scores={A:.64})
        self.assertEqual(apply(res,KNOWN,.65,True).diagnostics['sequence_decision'],'needs_review')

    def test_checkpoint_and_report_pins(self):
        reg=ArtifactRegistry(ROOT,ModelCatalog.from_file(ROOT/'catalog/models.json'))
        m=reg.get('lora/v311'); self.assertTrue(reg.readiness(m.artifact_id).ready)
        self.assertTrue(verify_bundle(m).endswith('score.weight'))
        data=json.loads((ROOT/'reports/threshold_v311/test_results.json').read_text())
        for n,sha in data['test_identities']['lora']['files'].items():
            self.assertEqual(hashlib.sha256((m.directory/n).read_bytes()).hexdigest(),sha)
        for name in ('random_forest','harness'):
            ident=data['test_identities'][name]
            self.assertEqual(reg.get(ident['artifact']).manifest_sha256,ident['manifest_sha256'])
        row=selected_first_pass(data); self.assertAlmostEqual(row['metrics']['open_set_accuracy'],72/96)
        self.assertAlmostEqual(row['metrics']['known_accuracy'],55/60)
        self.assertAlmostEqual(row['metrics']['unknown_detection_rate'],17/36)
        self.assertEqual(data['selected']['policy'],'final_gate')
        self.assertTrue(any(r.kind=='Threshold evaluation' for r in discover_reports(ROOT/'reports')[0]))

    def test_bundle_report_bound_is_persisted_revision_not_smoke(self):
        from system.tools import check_lora_v311 as check
        reg=ArtifactRegistry(ROOT,ModelCatalog.from_file(ROOT/'catalog/models.json'))
        m=reg.get('lora/v311')
        for revision in (None,'a'*40):
            with self.subTest(revision=revision):
                artifact=replace(m,options={**m.options,'base_model_revision':revision})
                with patch.object(check.a,'existing',return_value=SimpleNamespace(get=lambda _: artifact)):
                    result=check.check(ROOT)
                self.assertEqual(result['bound'],revision is not None)
                self.assertEqual(result['base_revision'],revision)
                self.assertFalse(result['inference_tested'])
                self.assertTrue(result['bundle_integrity'])

    def test_google_judge_token_limit(self):
        from system.fingerprinting.adapters.judge_transport import call_judge, JudgeDiagnosticError
        import httpx
        class Client:
            def post(self,url,**kw):
                self.body=kw['json']; return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{"family":"Llama","version":"Unknown"}'}}]})
        client=Client()
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic'}):
            call_judge('google','example',[],client=client)
        self.assertEqual(client.body['max_tokens'],4096)

class SequentialJobs(unittest.TestCase):
    setUpClass=classmethod(stage2.Stage2BackendTests.setUpClass.__func__)
    setUp=stage2.Stage2BackendTests.setUp
    tearDown=stage2.Stage2BackendTests.tearDown
    submit=stage2.Stage2BackendTests.submit
    worker=stage2.Stage2BackendTests.worker
    poll=stage2.Stage2BackendTests.poll

    def factory(self, profile, judge):
        outer=self
        class Target:
            def send_prompt(self,prompt):
                outer.calls.append(prompt); return outer.panel.get(prompt,'Original reply')
            def close(self): pass
        return make_stage2_gateway(profile_path(profile),live_judge=judge,provider_factory=lambda k,m:Target())

    def run_case(self, *, rf_model=A, harness_score=.84, lora_score=.65, harness_fail=False, lora_fail=False, profile='sequential_v311'):
        # All actual target responses come from one registered trace. No expected identity or original response is used for scoring.
        reg=ArtifactRegistry(ROOT,ModelCatalog.from_file(ROOT/'catalog/models.json'))
        rf=RandomForestPanelIdentifier(reg.get('random_forest/v3'))
        lora=LoRAProbeIdentifier(reg.get('lora/v311'))
        data=ROOT/'datasets/collector_raw/retrain-2026-12-01-known/raw'/rf_model/'fingerprint_v0.jsonl'
        records=[json.loads(line) for line in data.read_text(encoding='utf-8').splitlines()]
        self.panel={q.prompt_text:next(r['response_text'] for r in records if r['prompt_id']==q.probe_id and r['persona_id']=='BK4' and r['sample_index']==0 and not r.get('error')) for q in lora.required_probes()}
        # Model weights/labels are real, but the missing base model is mocked only in this test.
        original_get=ArtifactRegistry.get
        def bound(registry,aid):
            m=original_get(registry,aid)
            return replace(m,options={**m.options,'base_model_revision':'a'*40}) if aid=='lora/v311' else m
        raw_judge={'identified':{'model_key':B,'version':'3.8 Flash'},'fit_score':harness_score,
                   'handoff_to_next_method':False,'status':'Identified','reasons':[]}
        def predictor(self):
            if lora_fail:raise RuntimeError('simulated local inference unavailable')
            return lambda text:list(vector(A,lora_score).values())
        with patch.object(ArtifactRegistry,'get',bound),patch.object(HarnessIdentifier,'_run_legacy',side_effect=HarnessExecutionError('Harness diagnostic: judge_incomplete') if harness_fail else None,return_value=raw_judge) as judge,patch.object(LoRAProbeIdentifier,'_load_predictor',autospec=True,side_effect=predictor) as neural:
            response=self.submit(fingerprint_profile=profile,allow_live_judge=profile=='sequential_v311',include_chat_turn=True,expected_model_id=A)
            self.assertEqual(response.status_code,202,response.text)
            job=response.json()['job_id']; events=[]
            publish=self.store.publish_progress
            def capture(job_id, worker_id, method, phase):
                publish(job_id, worker_id, method, phase)
                status=self.poll(job_id)
                self.assertEqual(status['status'],'running')
                self.assertIsNotNone(status['partial_chat_turn'])
                self.assertEqual((status['progress_method'],status['progress_phase']),(method,phase))
                events.append((method,phase))
            with patch.object(self.store,'publish_progress',side_effect=capture):
                self.worker(profile_factory=self.factory).run_once()
            polled=self.poll(job)
            self.assertIsNone(polled['progress_method']); self.assertIsNone(polled['progress_phase'])
            self.assertEqual(polled['status'],'completed',polled)
            view=polled['result']['ui_result']; self.assertIsNone(polled['result']['model_id']); self.assertFalse(view['evidence']['identity_confirmed']); self.assertEqual(view['chat_turn']['reply'],'Original reply')
            # Only executed methods emit events, in true execution order. A
            # failure/early exit must not announce a skipped classifier.
            actual_methods=[r['method'] for r in view['method_candidates'] if r['status'] not in ('not_configured','skipped')]
            self.assertEqual(events,[(m,p) for m in actual_methods for p in ('collecting','identifying')])
            return view,judge.call_count,neural.call_count,polled['result']['target_queries']

    def test_real_rf_early_exit(self):
        v,h,l,qs=self.run_case(rf_model=B)
        self.assertEqual(v['sequential_decision']['method'],'random_forest'); self.assertEqual(v['sequential_decision']['candidate_model_id'],B)
        self.assertEqual([r['status'] for r in v['method_candidates']],['candidate','skipped','skipped'])
        self.assertEqual((h,l,len(qs)),(0,0,6))
        self.assertEqual(v['chat_turn']['relation'],'potential_mismatch'); self.assertEqual([c['model_id'] for c in v['chat_turn']['candidates']],[B])

    def test_harness_boundary_early_exit(self):
        v,h,l,qs=self.run_case(harness_score=.85)
        self.assertEqual(v['sequential_decision']['method'],'harness'); self.assertEqual(v['sequential_decision']['candidate_model_id'],B)
        self.assertEqual([r['status'] for r in v['method_candidates']],['handoff','candidate','skipped'])
        self.assertEqual((h,l,len(qs),len(set(qs))),(1,0,7,7))

    def test_lora_recovers_candidate_hidden_by_standalone_threshold(self):
        v,h,l,qs=self.run_case(lora_score=.66)
        self.assertEqual(v['sequential_decision']['method'],'lora'); self.assertEqual(v['sequential_decision']['candidate_model_id'],A)
        self.assertEqual([r['status'] for r in v['method_candidates']],['handoff','handoff','candidate'])
        self.assertEqual((h,l,len(qs)),(1,1,7)); self.assertEqual(v['chat_turn']['relation'],'no_mismatch_detected')

    def test_final_rejection(self):
        v,h,l,qs=self.run_case(lora_score=.64)
        self.assertEqual(v['sequential_decision']['status'],'unseen'); self.assertEqual(v['chat_turn']['relation'],'unseen'); self.assertEqual(v['chat_turn']['candidates'],[])
        self.assertEqual((h,l,len(qs)),(1,1,7))

    def test_harness_error_still_hands_off(self):
        v,h,l,qs=self.run_case(harness_fail=True,lora_score=.66)
        self.assertEqual(v['sequential_decision']['method'],'lora')
        self.assertEqual(v['method_candidates'][1]['status'],'error'); self.assertEqual(v['method_candidates'][1]['diagnostics']['error_category'],'judge_incomplete')
        self.assertEqual((h,l,len(qs)),(1,1,7))

    def test_lora_failure_is_review_not_unseen(self):
        v,h,l,qs=self.run_case(lora_fail=True)
        self.assertEqual(v['sequential_decision']['status'],'needs_review'); self.assertEqual(v['chat_turn']['relation'],'insufficient_evidence'); self.assertEqual(v['chat_turn']['candidates'],[])

    def test_individual_lora_retains_original_threshold(self):
        v,h,l,qs=self.run_case(profile='lora_v311',lora_score=.66)
        self.assertIsNone(v['sequential_decision']); self.assertEqual(v['chat_turn']['relation'],'unseen')
        self.assertEqual((h,l,len(qs)),(0,1,7))

    def test_disabled_lora_worker_blocks_before_requests(self):
        response=self.submit(fingerprint_profile='lora_v311',include_chat_turn=True,expected_model_id=A)
        self.assertEqual(response.status_code,202,response.text)
        with patch.dict('os.environ',{'SYSTEM_ENABLE_EXPERIMENTAL_LORA':'0'}):
            self.worker(profile_factory=lambda p,j:make_worker_profile(p,j)).run_once()
        self.assertEqual(self.poll(response.json()['job_id'])['error_code'],'LORA_OPERATOR_DISABLED'); self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main()

"""Regression checks for registered V3 artifacts and explicit unseen projection."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from system.fingerprinting.onboarding import artifacts as a, datasets as d
from system.fingerprinting.training import orchestrator as o
from system.fingerprinting.adapters.random_forest_panel import RandomForestPanelIdentifier
from system.fingerprinting.adapters.harness import HarnessIdentifier
from system.fingerprinting.schemas import Observation, ProbeIdentificationInput
from system.backend.ui_results import summarize_stage2_result
from system.backend.chat_results import build_chat_turn
from system.frontend.demo_ui.research_data import identify_kind, model_rows
ROOT=Path(__file__).resolve().parents[2]/'system'
HIDDEN={'claude-haiku-5.5','gpt-6.1-terra','gpt-6-luna','llama3.2-1b','qwen2.5-3b','gemma3-1b'}
DID='collector_raw/retrain-2026-12-01-unseen'; SID='six_probe_persona_v1'

class OpenSetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.reg=a.existing(ROOT)
    def context(self,ident):
        return ProbeIdentificationInput(probes={q.probe_id:Observation(q.prompt_text,'test response',prompt_id=q.probe_id) for q in ident.required_probes()})
    def test_ready_known_labels(self):
        for aid in ('harness/v3','random_forest/v3'):
            m=self.reg.get(aid);self.assertEqual(len(m.supported_models),10);self.assertFalse(HIDDEN&set(m.supported_models));self.assertTrue(self.reg.readiness(aid).ready)
        self.assertEqual(self.reg.get('harness/v3').supported_models,self.reg.get('random_forest/v3').supported_models)
    def test_unseen_dataset_guard(self):
        info=d.inspect_snapshot(ROOT,DID,SID);self.assertEqual(info['usage'],'evaluation_only');self.assertEqual(set(info['partitions']['test']['models']),HIDDEN)
        cfg=json.loads((ROOT/'config/training/retrain_open_set_v3.json').read_text());cfg['dataset_id']=DID
        with self.assertRaisesRegex(o.TrainingError,'Evaluation-only'):o.plan(ROOT,cfg,o.available_trainers())
    def test_rf_rejects_without_identity(self):
        m=self.reg.get('random_forest/v3');ident=RandomForestPanelIdentifier(m,predictor=lambda _:dict.fromkeys(m.supported_models,0.1));r=ident.identify(self.context(ident));self.assertTrue(r.diagnostics['unseen']);self.assertIsNone(r.candidate_model_id);self.assertIsNone(r.accepted_model_id)
        ident=RandomForestPanelIdentifier(m,predictor=lambda _:{k:1.0 if k==m.supported_models[0] else 0.0 for k in m.supported_models});r=ident.identify(self.context(ident));self.assertFalse(r.diagnostics['unseen']);self.assertEqual(r.candidate_model_id,m.supported_models[0]);self.assertIsNone(r.accepted_model_id)
    def test_harness_unknown_and_mock_distinct(self):
        m=self.reg.get('harness/v3');runner=lambda _: {'identified':{'model_key':None,'version':'Unknown'},'status':'Unknown model','fit_score':None,'handoff_to_next_method':True,'reasons':[]}
        for provider in ('google','mock'):
            ident=HarnessIdentifier(m,judge_provider=provider,runner=runner);r=ident.identify(self.context(ident));self.assertEqual(r.diagnostics.get('unseen',False),provider=='google');self.assertIsNone(r.candidate_model_id)
    def test_references_training_only(self):
        m=self.reg.get('harness/v3');r=json.loads((m.directory/'reference_report.json').read_text());self.assertEqual(r['reference_records'],480)
        self.assertEqual(set(r['models']),set(m.supported_models));self.assertFalse(r['judge_called']);self.assertFalse(r['test_used']);self.assertFalse(r['validation_used_for_references'])
    def test_public_unseen_has_no_card_or_identity(self):
        m=self.reg.get('random_forest/v3');ident=RandomForestPanelIdentifier(m,predictor=lambda _:dict.fromkeys(m.supported_models,0.1));r=ident.identify(self.context(ident));report=SimpleNamespace(fingerprint=SimpleNamespace(final=SimpleNamespace(status='needs_review'),stage2_attempts=[r],artifact_ids={'random_forest':m.artifact_id}),target_queries=list(ident.ids),initial_reply='Original answer')
        view=summarize_stage2_result(report,None,self.reg.catalog,'mock');row=next(x for x in view['method_candidates'] if x['method']=='random_forest');self.assertEqual(row['status'],'unseen');self.assertIsNone(row['candidate_model_id'])
        turn=build_chat_turn(report,view,'user prompt',{'expected_model_id':m.supported_models[0],'expected_card':None,'expected_source':'user_expectation'},self.reg.catalog,None);self.assertEqual(turn['relation'],'unseen');self.assertEqual(turn['candidates'],[]);self.assertEqual(turn['reply'],'Original answer')
    def test_stored_open_set_metrics(self):
        r=json.loads((ROOT/'reports/retrain_v3_open_set.json').read_text());self.assertEqual(identify_kind(r),'Open-set evaluation');self.assertEqual(r['primary']['known_correct'],51);self.assertEqual(r['primary']['unseen_correct'],14);rows=model_rows(r['test_metrics']);self.assertEqual(sum(x['Correct'] for x in rows),65);self.assertEqual(next(x for x in rows if x['Model']=='unseen')['Cases'],36)
if __name__=='__main__':unittest.main()

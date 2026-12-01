"""F6.1 contract, probe plan and live-review regression tests (no external calls)."""
from dataclasses import asdict
import unittest
from unittest.mock import patch

from system.backend.services.stage2 import make_stage2_gateway, ROOT
from system.backend.services.replay import load_demo_traces
from system.fingerprinting.schemas import (FingerprintRequest, IdentificationInput,
    ProbeIdentificationInput, Observation, ProbeQuestion, IdentificationResult, EvaluationCase)
from system.fingerprinting.pipeline import FingerprintPipeline
from system.fingerprinting.strategies import (SingleMethodStrategy, FallbackStrategy,
    RunAllStrategy, ReplayTargetClient)
from system.fingerprinting.evaluation import EvaluationRunner
from system.fingerprinting.adapters.lora import LoRAIdentifier
from system.fingerprinting.adapters.random_forest import RandomForestIdentifier
from system.fingerprinting.model_catalog import ModelCatalog
from system.fingerprinting.registry import ArtifactRegistry


def question(i, text=None):
    return ProbeQuestion(i, text or f'Fixed question {i}')


def observation(p, answer=None):
    return Observation(p.prompt_text, answer or f'Answer {p.probe_id}', p.probe_id)


class ProbeMethod:
    evidence_policy = 'probe_only'

    def __init__(self, name, probes):
        self.name = name
        self.probes = probes
        self.calls = []

    def required_probes(self):
        return self.probes

    def identify(self, context):
        self.calls.append(context)
        # Simulate a feature derived solely from the required probe texts.
        score = sum(len(o.response_text) for o in context.probes.values()) / 1000
        return IdentificationResult(self.name, 'unknown', score=score, score_type='test_score')


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c = map(question, ['a', 'b', 'c'])
        self.rf = ProbeMethod('random_forest', [self.a, self.b])
        self.harness = ProbeMethod('harness', [self.b, self.c])
        self.answers = {p.probe_id: observation(p) for p in (self.a, self.b, self.c)}

    def test_pipeline_and_method_receive_only_probe_evidence(self):
        strategy = FallbackStrategy([self.rf, self.harness], probe_only=True, max_probes=3)
        pipeline = FingerprintPipeline(None, strategy, stage1_enabled=False)
        client = ReplayTargetClient(self.answers)
        request = FingerprintRequest('r', Observation('PRIVATE PROMPT', 'PRIVATE REPLY'),
                                     'expected', 'family', 'deployment', 'risk')
        with patch.object(strategy, 'execute', wraps=strategy.execute) as execute:
            result = pipeline.run(request, client)
        self.assertEqual(result.stage1.verdict, 'skipped')
        self.assertEqual(type(execute.call_args.args[0]), ProbeIdentificationInput)
        self.assertEqual(asdict(execute.call_args.args[0]), {'probes': {}})
        self.assertEqual(client.asked, ['a', 'b', 'c'])
        for method, ids in [(self.rf, ['a','b']), (self.harness, ['b','c'])]:
            context = method.calls[0]
            self.assertEqual(type(context), ProbeIdentificationInput)
            self.assertEqual(list(context.probes), ids)
            self.assertEqual(set(asdict(context)), {'probes'})
            for attr in ('initial','conversation_history','deployment_id','domain','expected_model_id'):
                self.assertFalse(hasattr(context, attr))
            self.assertNotIn('PRIVATE', repr(context))

    def test_evidence_mutation_is_local_and_plan_is_frozen(self):
        strategy = RunAllStrategy([self.rf,self.harness], probe_only=True, max_probes=3)
        original = self.rf.identify
        def mutate(context):
            result = original(context)
            context.probes.clear()
            return result
        self.rf.identify = mutate
        self.rf.probes.append(question('unapproved'))
        client = ReplayTargetClient(self.answers)
        run = strategy.execute(ProbeIdentificationInput(), client)
        self.assertEqual(client.asked, ['a','b','c'])
        self.assertEqual(run.probe_ids_collected, ['a','b','c'])
        self.assertEqual(list(self.harness.calls[0].probes), ['b','c'])

    def test_incompatible_methods_rejected_before_inference(self):
        for policy in ('legacy_initial', None):
            with self.subTest(policy=policy):
                self.rf.evidence_policy = policy
                with self.assertRaisesRegex(ValueError, 'not a declared probe-only'):
                    SingleMethodStrategy(self.rf, probe_only=True)
        self.assertEqual(self.rf.calls, [])
        registry = ArtifactRegistry(ROOT, ModelCatalog.from_file(ROOT/'catalog/models.json'))
        for method in (RandomForestIdentifier(registry.get('random_forest/v1')),
                       LoRAIdentifier(registry.get('lora/v2'))):
            with self.assertRaisesRegex(ValueError,'not a declared probe-only'):
                SingleMethodStrategy(method, probe_only=True)
            self.assertFalse(SingleMethodStrategy(method).probe_only)

    def test_reject_invalid_probe_plans(self):
        for probes, message in [([], 'at least one'), ([self.a,self.a], 'Duplicate'),
                                ([question('UI-INITIAL')], 'reserved'),
                                ([question('b','conflicting text')], 'Conflicting')]:
            with self.subTest(probes=probes):
                self.rf.probes=probes
                with self.assertRaisesRegex(ValueError,message):
                    FallbackStrategy([self.rf,self.harness],probe_only=True)
        self.rf.probes=[self.a,self.b]
        with self.assertRaisesRegex(ValueError,'exceeds budget'):
            FallbackStrategy([self.rf,self.harness],probe_only=True,max_probes=2)

    def test_reject_legacy_context_and_wrong_precollected_evidence(self):
        strategy=SingleMethodStrategy(self.rf,probe_only=True)
        with self.assertRaisesRegex(ValueError,'requires ProbeIdentificationInput'):
            strategy.execute(IdentificationInput(Observation('prompt','reply')))
        for evidence in ({'UI-INITIAL': observation(question('UI-INITIAL'))},
                         {'a': observation(question('a','wrong text'))},
                         {'a': Observation(self.a.prompt_text,'wrong ID','b')}):
            with self.assertRaises(ValueError):
                strategy.execute(ProbeIdentificationInput(evidence))
        self.assertEqual(self.rf.calls,[])

    def test_failed_probe_not_reissued_and_other_method_can_continue(self):
        # First method fails on a; second has a different plan and can still run.
        client=ReplayTargetClient({'b':self.answers['b'],'c':self.answers['c']})
        strategy=FallbackStrategy([self.rf,self.harness],probe_only=True)
        run=strategy.execute(ProbeIdentificationInput(),client)
        self.assertEqual(client.asked,['a','b','c'])
        self.assertEqual([a.outcome for a in run.attempts],['error','unknown'])
        # Both methods share a failed probe; the second must not retry it.
        self.harness.probes=[self.a,self.c]
        strategy=FallbackStrategy([self.rf,self.harness],probe_only=True)
        client=ReplayTargetClient({})
        run=strategy.execute(ProbeIdentificationInput(),client)
        self.assertEqual(client.asked,['a'])
        self.assertEqual([a.outcome for a in run.attempts],['error','error'])

    def test_probe_dependency_and_offline_evaluation(self):
        strategy=SingleMethodStrategy(self.rf,probe_only=True)
        request=FingerprintRequest('r',Observation('unrelated','reply'))
        case=EvaluationCase('r',request,'actual','family','data','split',replay_probes=self.answers)
        score1=EvaluationRunner.stage2([case],strategy).rows[0]['attempts'][0]['score']
        altered={**self.answers,'a':observation(self.a,'longer response text for probe a')}
        case=EvaluationCase('r',request,'actual','family','data','split',replay_probes=altered)
        score2=EvaluationRunner.stage2([case],strategy).rows[0]['attempts'][0]['score']
        self.assertNotEqual(score1,score2)

    def test_real_gateway_rejects_legacy_rf_profile(self):
        with self.assertRaisesRegex(ValueError,'not a declared probe-only'):
            make_stage2_gateway(ROOT/'config/experiments/random_forest_only.yaml')

    def test_real_rf_and_harness_independent_of_initial_prompt_and_reply(self):
        trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
        seen=[]; payloads=[]; initial={'text':'FIRST PRIVATE REPLY'}
        answers={}
        class Target:
            def send_completed(self,prompt,history=()):
                seen.append((prompt,history))
                return answers[prompt] if prompt in answers else initial['text']
        gateway=make_stage2_gateway(provider_factory=lambda key,model:Target())
        self.assertTrue(gateway.workflow.pipeline.stage2.probe_only)
        harness,rf=gateway.workflow.pipeline.stage2.identifiers
        answers.update({p.prompt_text:trace['answers'][p.probe_id] for p in harness.required_probes()})
        runner=harness._runner
        def capture(payload):
            payloads.append(payload)
            return runner(payload)
        harness._runner=capture
        reports=[]
        for prompt,reply,history in [('FIRST PRIVATE PROMPT','FIRST PRIVATE REPLY',[]),
                ('SECOND PRIVATE PROMPT','SECOND PRIVATE REPLY',[{'prompt':'PRIVATE HISTORY','reply':'PRIVATE ANSWER'}])]:
            seen.clear();initial['text']=reply
            with patch.object(rf,'identify',wraps=rf.identify) as identify:
                report=gateway.analyze(prompt,api_key='fake',target_model='alias',conversation_history=history)
            self.assertEqual(report.initial_reply,reply)
            self.assertEqual(len(seen),7)
            self.assertEqual(seen[0],(prompt,history or ()))
            self.assertTrue(all(not h for _,h in seen[1:]))
            self.assertEqual(len(set(report.target_queries)),7)
            self.assertEqual(report.fingerprint.stage1.verdict,'skipped')
            self.assertEqual(set(asdict(identify.call_args.args[0])),{'probes'})
            self.assertEqual(set(identify.call_args.args[0].probes),set(rf.ids))
            self.assertEqual(report.fingerprint.final.status,'needs_review')
            reports.append(report.fingerprint.stage2_attempts[1])
        self.assertEqual(payloads[0],payloads[1])
        self.assertNotIn('PRIVATE',str(payloads))
        self.assertEqual(reports[0].model_scores,reports[1].model_scores)
        self.assertEqual(reports[0].candidate_model_id,reports[1].candidate_model_id)
        self.assertEqual(reports[0].candidate_model_id,'claude-haiku-4.5')
        # Compare with the former input path using the same real artifact and replay.
        legacy = FallbackStrategy([harness,rf])
        observations={p.probe_id:Observation(p.prompt_text, trace['answers'][p.probe_id], p.probe_id,
                      completed_blank=not trace['answers'][p.probe_id].strip()) for p in harness.required_probes()}
        old=legacy.execute(IdentificationInput(Observation('legacy prompt','legacy reply')),
                           ReplayTargetClient(observations))
        self.assertEqual(old.attempts[1].model_scores,reports[0].model_scores)
        self.assertEqual(old.attempts[1].candidate_model_id,reports[0].candidate_model_id)


if __name__ == '__main__': unittest.main()

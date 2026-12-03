import re
import unittest
from unittest.mock import patch
from tests.core import test_backend_stage2 as stage2
from tests.core import test_identity_onboarding as identities
from system.backend.services.profiles import PROFILES, profile_path, profile_snapshot
from system.backend.services.stage2 import make_stage2_gateway
from system.frontend.demo_ui.style import CSS, heatmap_style
from system.fingerprinting.onboarding.identities import validate_spec, register, collector

class ProfileJobs(unittest.TestCase):
    setUpClass = classmethod(stage2.Stage2BackendTests.setUpClass.__func__)
    setUp = stage2.Stage2BackendTests.setUp
    tearDown = stage2.Stage2BackendTests.tearDown
    submit = stage2.Stage2BackendTests.submit
    worker = stage2.Stage2BackendTests.worker
    poll = stage2.Stage2BackendTests.poll
    def factory(self, profile, judge):
        def provider(key, model):
            outer=self
            class Target:
                def send_prompt(self,prompt):
                    outer.calls.append(prompt)
                    return outer.answers.get(prompt,'Original answer')
                def close(self): pass
            return Target()
        return make_stage2_gateway(profile_path(profile),live_judge=judge,provider_factory=provider)
    def test_actual_rf_versions_selected_per_job(self):
        worker=self.worker(profile_factory=self.factory)
        for p in ('rf_v3',):
            self.calls.clear()
            r=self.submit(fingerprint_profile=p,include_chat_turn=True,expected_model_id='claude-haiku-4.5')
            self.assertEqual(r.status_code,202,r.text)
            job=r.json()['job_id'];worker.run_once();d=self.poll(job)
            self.assertEqual(d['status'],'completed',d)
            v=d['result']['ui_result'];self.assertEqual(v['evidence']['fingerprint_profile'],p)
            self.assertEqual(len(self.calls),PROFILES[p][2]+1)
            rows={x['method']:x for x in v['method_candidates']}
            self.assertEqual(rows['random_forest']['artifact_id'],'random_forest/v'+p[-1])
            self.assertEqual(rows['harness']['status'],'mock_judge' if p.startswith('combined') else 'not_configured')
            self.assertEqual(v['chat_turn']['reply'],'Original answer');self.assertIsNone(d['result']['model_id'])
    def test_invalid_profile_or_consent_rejected_before_credentials(self):
        for p,j in [('../../config',False),('rf_v3',True),('harness_v3',False),('sequential_v311',False),('combined_v2',False),('combined_v3',False),('rf_v2',False),('harness_v2',True),('lora_v311',True)]:
            self.assertEqual(self.submit(fingerprint_profile=p,allow_live_judge=j).status_code,422)
        self.assertFalse(list(self.vault.folder.glob('*.secret')))
    def test_explicit_profile_never_falls_back(self):
        r=self.submit(fingerprint_profile='rf_v3');self.assertEqual(r.status_code,202)
        job=r.json()['job_id'];self.worker().run_once();d=self.poll(job)
        self.assertEqual(d['error_code'],'PROFILE_WORKER_UNSUPPORTED');self.assertEqual(self.calls,[])
        self.assertFalse(list(self.vault.folder.glob('*.secret')))
    def test_changed_profile_snapshot_fails_before_target(self):
        r=self.submit(fingerprint_profile='rf_v3');self.assertEqual(r.status_code,202)
        job=r.json()['job_id']
        with patch('system.backend.services.profiles.profile_snapshot',return_value={'different':True}):
            self.worker(profile_factory=self.factory).run_once()
        self.assertEqual(self.poll(job)['error_code'],'PROFILE_CHANGED');self.assertEqual(self.calls,[])
    def test_harness_only_requires_operator_support(self):
        r=self.submit(fingerprint_profile='harness_v3',allow_live_judge=True);self.assertEqual(r.status_code,202)
        job=r.json()['job_id']
        def unavailable(*args): raise ValueError('No judge')
        self.worker(profile_factory=unavailable).run_once()
        self.assertEqual(self.poll(job)['error_code'],'PROFILE_UNAVAILABLE');self.assertEqual(self.calls,[])
    def test_actual_worker_judge_disabled_and_missing_credential(self):
        from system.backend.services.profiles import make_worker_profile
        for enabled, expected in [(False,'JUDGE_OPERATOR_DISABLED'),(True,'JUDGE_CREDENTIAL_MISSING')]:
            r=self.submit(fingerprint_profile='harness_v3',allow_live_judge=True)
            self.assertEqual(r.status_code,202,r.text)
            job=r.json()['job_id']
            with patch.dict('os.environ',{'GEMINI_API_KEY':'','OPENAI_API_KEY':''}):
                self.worker(profile_factory=lambda p,j:make_worker_profile(p,j,allow_live_judge=enabled)).run_once()
            self.assertEqual(self.poll(job)['error_code'],expected)
            self.assertEqual(self.calls,[])
            self.assertFalse(list(self.vault.folder.glob('*.secret')))

    def test_loaded_pipeline_snapshot_checked_before_target(self):
        r=self.submit(fingerprint_profile='rf_v3');self.assertEqual(r.status_code,202)
        job=r.json()['job_id']
        self.worker(profile_factory=lambda p,j:make_stage2_gateway(stage2.ROOT/'config/experiments/live_rf_v2.yaml')).run_once()
        self.assertEqual(self.poll(job)['error_code'],'PROFILE_CHANGED')
        self.assertEqual(self.calls,[])
        self.assertFalse(list(self.vault.folder.glob('*.secret')))

    def test_harness_v3_only_with_simulated_judge(self):
        # Exercise the real adapter/result projection but replace the external judge subprocess.
        from system.fingerprinting.adapters.harness import HarnessIdentifier
        result={'identified':{'model_key':None,'version':'Unknown'},'fit_score':0.2,
                'handoff_to_next_method':True,'status':'Unknown model','reasons':[]}
        r=self.submit(fingerprint_profile='harness_v3',allow_live_judge=True,
                      include_chat_turn=True,expected_model_id='claude-haiku-4.5')
        self.assertEqual(r.status_code,202,r.text)
        job=r.json()['job_id']
        with patch.object(HarnessIdentifier,'_run_legacy',return_value=result) as judge:
            self.worker(profile_factory=self.factory).run_once()
        d=self.poll(job); self.assertEqual(d['status'],'completed',d)
        self.assertEqual(judge.call_count,1); self.assertEqual(len(self.calls),7)
        v=d['result']['ui_result']; rows={x['method']:x for x in v['method_candidates']}
        self.assertEqual(rows['harness']['artifact_id'],'harness/v3')
        self.assertEqual(rows['harness']['status'],'unseen')
        self.assertEqual(rows['random_forest']['status'],'not_configured')
        self.assertEqual(v['chat_turn']['relation'],'unseen')
        self.assertIsNone(d['result']['model_id'])
    def test_all_profiles_build_review_only(self):
        for p,meta in PROFILES.items():
            if 'lora/v311' in meta[5]:
                self.assertEqual(tuple(profile_snapshot(p)['manifests']),meta[5]); continue  # unbound adapter; covered by simulated bound tests
            g=make_stage2_gateway(profile_path(p));self.assertTrue(g.workflow.pipeline.stage2.probe_only)
            self.assertEqual(len({q.probe_id for m in g.workflow.pipeline.stage2.identifiers for q in m.required_probes()}),meta[2])
            self.assertEqual(tuple(profile_snapshot(p)['manifests']),meta[5])

class RegistrationTests(unittest.TestCase):
    setUp=identities.IdentityOnboardingTests.setUp
    def test_custom_identity_is_registered_but_collector_disabled(self):
        s=validate_spec(self.s);res=register(self.root,s,True)
        self.assertEqual(res['status'],'registered');self.assertFalse(collector(self.mp)[1]['new-1']['enabled'])
        self.assertFalse(res['classifier_artifacts_changed']);self.assertFalse(res['automatic_activation'])
    def test_reserved_unseen_is_not_identity(self):
        with self.assertRaises(ValueError):validate_spec({**self.s,'model_id':'unseen'})

class ThemeTests(unittest.TestCase):
    def test_heatmap_contrast(self):
        def lum(rgb):
            def linear(v):
                x=v/255;return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
            return sum(w*linear(v) for w,v in zip((.2126,.7152,.0722),rgb))
        for i in range(1,101):
            s=heatmap_style(i,100);rgb=tuple(map(int,re.search(r'rgb\((\d+), (\d+), (\d+)\)',s).groups()))
            foreground=0 if '#000000' in s else 1
            a,b=sorted((lum(rgb),foreground));self.assertGreaterEqual((b+.05)/(a+.05),4.5)
        self.assertEqual(heatmap_style(0,100),'');self.assertNotIn('!important',CSS)


class ProfilePreflightTests(unittest.TestCase):
    def test_preflight_loads_real_rf_and_checks_judge_without_calls(self):
        from system.tools.check_live_profiles import check_profile
        with patch.dict('os.environ',{'GEMINI_API_KEY':'','OPENAI_API_KEY':''}):
            with patch('system.backend.services.stage2.make_target') as target:
                result=check_profile('rf_v3')
                self.assertTrue(result['ready'],result)
                self.assertTrue(result['rf_feature_sources_match'])
                self.assertEqual(result['provider_requests'],0)
                result=check_profile('harness_v3')
                self.assertEqual(result['category'],'JUDGE_OPERATOR_DISABLED')
                result=check_profile('harness_v3',live_judge=True)
                self.assertEqual(result['category'],'JUDGE_CREDENTIAL_MISSING')
                target.assert_not_called()

    def test_preflight_reports_artifact_failure_before_loading(self):
        from system.tools.check_live_profiles import check_profile
        from system.fingerprinting.registry import ReadinessReport
        with patch('system.tools.check_live_profiles.ArtifactRegistry.readiness',return_value=ReadinessReport('random_forest/v3',False,(),('classifier.joblib',),())):
            with patch('system.tools.check_live_profiles.make_worker_profile') as factory:
                result=check_profile('rf_v3')
        self.assertEqual(result['category'],'ARTIFACT_NOT_READY')
        self.assertEqual(result['artifacts']['random_forest/v3']['checksum_failures'],['classifier.joblib'])
        factory.assert_not_called()

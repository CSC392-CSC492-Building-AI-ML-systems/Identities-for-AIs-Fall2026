"""F5: real parser and RF, HTTP transport doubles only; no network credentials."""
import json
import os
import unittest
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
import httpx
from system.backend.providers.openai import OpenAIResponsesProvider, ProviderRequestError
from system.backend.providers.targets import TextRESTProvider, make_target
from system.backend.services.stage2 import NoRetryTargetClient
from system.fingerprinting.schemas import ProbeQuestion
from system.fingerprinting.adapters.judge_transport import call_judge
from tests.core import test_backend_stage2 as stage2


def response(provider, text):
    if provider=='openai':
        return {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':text}]}]}
    if provider=='anthropic':
        return {'stop_reason':'end_turn','content':[{'type':'thinking','thinking':'hidden'},{'type':'text','text':text}]}
    if provider=='google':
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'hidden','thought':True},{'text':text}]}}]}
    return {'done':True,'done_reason':'stop','message':{'content':text,'thinking':'hidden'}}


def target(provider, client):
    return OpenAIResponsesProvider('SECRET','alias',client=client) if provider=='openai' else TextRESTProvider(provider,'SECRET','alias',client=client)


class ProviderTests(unittest.TestCase):
    def test_explicit_blank_all_providers(self):
        for provider in ('openai','anthropic','google','ollama'):
            with self.subTest(provider=provider), httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200,json=response(provider,'  ')))) as client:
                obs=NoRetryTargetClient(target(provider,client).send_completed,completed_text=True).ask(ProbeQuestion('P','question'))
                self.assertTrue(obs.completed_blank); self.assertEqual(obs.response_text,'  ')

    def test_text_and_credentials_fixed_routes(self):
        urls={'openai':'https://api.openai.com/v1/responses','anthropic':'https://api.anthropic.com/v1/messages','google':'https://generativelanguage.googleapis.com/v1beta/models/alias:generateContent','ollama':'http://127.0.0.1:11434/api/chat'}
        for provider,url in urls.items():
            calls=[]
            def handler(req):
                calls.append(req)
                return httpx.Response(200,json=response(provider,'answer'))
            with self.subTest(provider=provider), httpx.Client(transport=httpx.MockTransport(handler)) as client:
                self.assertEqual(target(provider,client).send_completed('question'),'answer')
                self.assertEqual(len(calls),1); self.assertEqual(str(calls[0].url),url)
                self.assertNotIn('SECRET',calls[0].content.decode())
                self.assertEqual('SECRET' in str(dict(calls[0].headers)),provider!='ollama')

    def test_missing_blocked_truncated_tool_outputs_are_errors(self):
        cases=[('openai',{'status':'completed','output':[]}),('openai',{'status':'incomplete','output':[]}),('openai',{'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':None}]}]}),('anthropic',{'stop_reason':'max_tokens','content':[{'type':'text','text':''}]}),('anthropic',{'stop_reason':'end_turn','content':[{'type':'thinking','thinking':'secret'}]}),('google',{'candidates':[{'finishReason':'SAFETY'}]}),('google',{'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'secret','thought':True}]}}]}),('ollama',{'done':True,'done_reason':'length','message':{'content':''}}),('ollama',{'done':True,'done_reason':'stop','message':{'content':'','tool_calls':[{}]}})]
        for provider,body in cases:
            with self.subTest(provider=provider,body=body), httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=body))) as client:
                with self.assertRaises(ProviderRequestError): target(provider,client).send_completed('question')

    def test_refusal_is_text_not_blank(self):
        data={'status':'completed','output':[{'type':'message','content':[{'type':'refusal','refusal':'I cannot assist.'}]}]}
        with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=data))) as client:
            self.assertEqual(target('openai',client).send_completed('q'),'I cannot assist.')

    def test_redirect_and_rate_limit_no_retry(self):
        for provider in ('openai','anthropic','google','ollama'):
            for status in (302,429):
                calls=[]
                def handler(req):
                    calls.append(req); return httpx.Response(status,headers={'location':'https://example.invalid/'},json={'error':'SECRET'})
                with self.subTest(provider=provider,status=status), httpx.Client(transport=httpx.MockTransport(handler),follow_redirects=True) as client:
                    t=NoRetryTargetClient(target(provider,client).send_completed,completed_text=True)
                    for _ in range(2):
                        with self.assertRaises(RuntimeError) as e: t.ask(ProbeQuestion('P','question'))
                        self.assertNotIn('SECRET',str(e.exception))
                    self.assertEqual(len(calls),1)

    def test_judge_contract_fixed_route_one_call(self):
        for provider,key in [('google','GEMINI_API_KEY'),('openai','OPENAI_API_KEY')]:
            calls=[]
            text=json.dumps({'family':'Claude','version':'Claude Haiku 4.5'})
            def handler(req):
                calls.append(req); return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':text}}]})
            with self.subTest(provider=provider), patch.dict(os.environ,{key:'JUDGE_ONLY'}), httpx.Client(transport=httpx.MockTransport(handler)) as client:
                self.assertEqual(call_judge(provider,'judge',[{'role':'user','content':'reference'}],client=client),text)
                self.assertEqual(len(calls),1); self.assertEqual(calls[0].headers['Authorization'],'Bearer JUDGE_ONLY')

    def test_judge_rejects_bad_response_without_retry(self):
        for body in ({'choices':[{'finish_reason':'length','message':{'content':'{}'}}]}, {'choices':[{'finish_reason':'stop','message':{'content':'not JSON'}}]}):
            calls=[]
            def handler(req):
                calls.append(req); return httpx.Response(200,json=body)
            with patch.dict(os.environ,{'GEMINI_API_KEY':'JUDGE_ONLY'}), httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with self.assertRaises(RuntimeError): call_judge('google','judge',[],client=client)
                self.assertEqual(len(calls),1)

    def test_real_harness_worker_uses_bounded_judge_transport(self):
        # Exercise actual pinned reference/rule code in its own interpreter.
        # The only replacement is HTTPX transport; no network connection.
        root=stage2.ROOT
        worker=root/'fingerprinting/adapters/harness_worker.py'
        artifact=root/'models/harness/v2'
        code="""
import sys, runpy, httpx, json, os
from unittest.mock import patch
worker, artifact = sys.argv[1:]
sys.path.insert(0, os.path.dirname(worker))
original = httpx.Client
calls=[]
def handler(req):
    calls.append(str(req.url))
    assert req.headers['Authorization']=='Bearer FAKE_JUDGE'
    data=json.loads(req.content)
    assert data['max_tokens']==4096 and len(data['messages'])==2
    return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'family':'Claude','version':'Claude Haiku 4.5','family_confidence':0.8,'version_confidence':0.8,'reason':'synthetic'})}}]})
with patch('httpx.Client',side_effect=lambda **kw: original(transport=httpx.MockTransport(handler),**kw)):
    sys.argv=[worker,artifact]
    runpy.run_path(worker,run_name='__main__')
assert len(calls)==1 and calls[0].endswith('/chat/completions')
"""
        answers={p:'Example text' for p in ('LM-01','LM-05','LM-06','I1','I2','V1-15')}
        payload={'answers':answers,'judge_provider':'google','judge_model':'fake-judge','handoff_below':0.7}
        proc=subprocess.run([sys.executable,'-B','-c',code,str(worker),str(artifact)],input=json.dumps(payload),text=True,capture_output=True,env={**os.environ,'GEMINI_API_KEY':'FAKE_JUDGE'},timeout=30)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertIn('__FINGERPRINTING_HARNESS_RESULT__=',proc.stdout)
        result=json.loads(proc.stdout.split('__FINGERPRINTING_HARNESS_RESULT__=')[-1])
        self.assertEqual(result['public_harness']['judge_candidate_model_id'],'claude-haiku-4.5')
        self.assertIn('rule',result['public_harness'])


class ProviderJobTests(stage2.Stage2BackendTests):
    # Reuse the existing isolated DB/HTTP fixture, and its real RF artifact.
    def test_additional_provider_jobs_real_rf(self):
        for provider in ('anthropic','google','ollama'):
            with self.subTest(provider=provider):
                calls=[]
                def handler(req):
                    calls.append(req)
                    d=json.loads(req.content)
                    prompt=d['contents'][0]['parts'][0]['text'] if provider=='google' else d['messages'][0]['content']
                    return httpx.Response(200,json=response(provider,self.answers.get(prompt,'')))
                with httpx.Client(transport=httpx.MockTransport(handler)) as transport, patch('system.backend.services.stage2.make_target',side_effect=lambda p,k,m:TextRESTProvider(p,k,m,client=transport)):
                    r=self.submit(provider=provider,api_key=None if provider=='ollama' else stage2.KEY)
                    self.assertEqual(r.status_code,202,r.text)
                    self.worker().run_once()
                    result=self.poll(r.json()['job_id'])['result']
                    self.assertEqual(result['ui_result']['evidence']['target_provider'],provider)
                    self.assertIsNone(result['model_id'])
                    self.assertEqual(result['ui_result']['method_candidates'][2]['candidate_model_id'],'claude-haiku-4.5')
                    self.assertEqual(len(calls),7)

    def test_non_openai_legacy_rejected_and_cloud_key_required(self):
        self.assertEqual(self.submit(provider='google',mode='live_target_mock_judge').status_code,422)
        self.assertEqual(self.submit(provider='anthropic',api_key=None).status_code,422)

if __name__=='__main__': unittest.main()

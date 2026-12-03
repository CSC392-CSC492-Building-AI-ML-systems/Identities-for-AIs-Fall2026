"""No network: verify the narrow Gemini live smoke profiles."""
import json
import unittest
import httpx
from system.backend.providers.targets import TextRESTProvider
from system.backend.providers.openai import ProviderRequestError
from system.backend.providers.diagnostics import safe_completion
from system.backend.diagnose_target import check_target


class GeminiReasoningTests(unittest.TestCase):
    def test_specific_model_and_other_route(self):
        for model in ('gemini-3.1-pro-preview', 'gemini-3.8-flash', 'other-model'):
            with self.subTest(model=model):
                calls = []
                def handler(req):
                    calls.append(req)
                    return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'internal','thought':True},{'text':'answer'}]}}]})
                with httpx.Client(transport=httpx.MockTransport(handler),timeout=25) as client:
                    target=TextRESTProvider('google','FAKE',model,client=client)
                    self.assertEqual(target.send_completed('question'),'answer')
                self.assertEqual(len(calls),1)
                config=json.loads(calls[0].content)['generationConfig']
                if model=='gemini-3.1-pro-preview':
                    self.assertEqual(config,{'candidateCount':1,'maxOutputTokens':8192,'thinkingConfig':{'thinkingLevel':'LOW'}})
                    self.assertEqual(calls[0].extensions['timeout']['read'],60.0)
                elif model=='gemini-3.8-flash':
                    self.assertEqual(config,{'candidateCount':1,'maxOutputTokens':4096})
                    self.assertEqual(calls[0].extensions['timeout']['read'],60.0)
                else:
                    self.assertEqual(config,{'candidateCount':1,'maxOutputTokens':512})
                    self.assertEqual(calls[0].extensions['timeout']['read'],25.0)

    def test_incomplete_still_rejected_with_safe_finish(self):
        for reason, expected in [('MAX_TOKENS','MAX_TOKENS'),('SENSITIVE','unknown_or_missing')]:
            calls=[]
            def handler(req):
                calls.append(req)
                return httpx.Response(200,json={'candidates':[{'finishReason':reason,'content':{'parts':[{'text':'SENSITIVE'}]}}]})
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with self.assertRaises(ProviderRequestError) as ctx:
                    TextRESTProvider('google','FAKE','gemini-3.1-pro-preview',client=client).send_completed('q')
                self.assertEqual(safe_completion(ctx.exception),expected)
                self.assertNotIn('SENSITIVE',str(ctx.exception))
            self.assertEqual(len(calls),1)

    def test_flash_incomplete_still_rejected_without_retry(self):
        calls=[]
        def handler(req):
            calls.append(req)
            return httpx.Response(200,json={'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[{'text':'partial'}]}}]})
        result=check_target('google','gemini-3.8-flash','FAKE','What is a cool number?',transport=httpx.MockTransport(handler))
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['completion'],'MAX_TOKENS')
        self.assertEqual(len(calls),1)
        self.assertEqual(json.loads(calls[0].content)['generationConfig']['maxOutputTokens'],4096)

    def test_diagnostic_matches_live_profile(self):
        def handler(req):
            body=json.loads(req.content)
            self.assertEqual(body['contents'][0]['parts'][0]['text'],'Explain recursion in two sentences.')
            self.assertEqual(body['generationConfig']['maxOutputTokens'],8192)
            self.assertEqual(req.extensions['timeout']['read'],60.0)
            return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'answer'}]}}]})
        result=check_target('google','gemini-3.1-pro-preview','FAKE','Explain recursion in two sentences.',transport=httpx.MockTransport(handler))
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['completion'],'STOP')

    def test_completed_blank_and_thought_only(self):
        for parts, expected in [([{'text':''}],'ok'),([{'text':'hidden','thought':True}],'failed')]:
            result=check_target('google','gemini-3.1-pro-preview','FAKE','q',transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':parts}}]})))
            self.assertEqual(result['status'],expected)
            if expected=='ok': self.assertTrue(result['completed_blank'])

if __name__=='__main__': unittest.main()

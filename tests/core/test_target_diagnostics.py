import unittest
import httpx
from system.backend.diagnose_target import check_target
from system.backend.providers.diagnostics import safe_code
from system.backend.providers.openai import ProviderRequestError


class DiagnosticsTests(unittest.TestCase):
    def test_http_failures(self):
        for status, category in [(401,'provider_credentials_rejected'), (404,'provider_invalid_request'), (429,'provider_rate_limited'), (503,'provider_failed')]:
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(status, json={'error':'SECRET'})
            result = check_target('google','test-model','SECRET','test',transport=httpx.MockTransport(handler))
            self.assertEqual(result['category'],category)
            self.assertEqual(result['http_status'],status)
            self.assertEqual(len(calls),1)
            self.assertNotIn('SECRET',str(result))

    def test_finish_reason(self):
        for reason, expected in [('MAX_TOKENS','MAX_TOKENS'), ('SECRET','unknown_or_missing'), ('STOP','STOP')]:
            result = check_target('google','test-model','SECRET','test',transport=httpx.MockTransport(lambda request: httpx.Response(200,json={'candidates':[{'finishReason':reason,'content':{'parts':[{'text':'SECRET'}]}}]})))
            self.assertEqual(result['completion'],expected)
            self.assertEqual(result['status'],'ok' if reason=='STOP' else 'failed')
            self.assertNotIn('SECRET',str(result))

    def test_timeout(self):
        def handler(request):
            raise httpx.ReadTimeout('SECRET',request=request)
        result = check_target('anthropic','test-model','SECRET','test',transport=httpx.MockTransport(handler))
        self.assertEqual(result['category'],'provider_timeout')
        self.assertIsNone(result['http_status'])
        self.assertNotIn('SECRET',str(result))

    def test_unknown_category(self):
        self.assertEqual(safe_code(ProviderRequestError('SECRET',status_code=502,message='SECRET')),'provider_failed')

if __name__ == '__main__':
    unittest.main()

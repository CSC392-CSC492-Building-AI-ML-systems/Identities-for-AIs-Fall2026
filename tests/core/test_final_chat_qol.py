"""Final UI polish: pure helpers, actual owner-scoped persistence, no external calls."""
import base64
import importlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from system.backend.jobs.live_store import SqliteLiveJobStore
from system.backend.jobs.store import JobStateError
from system.backend.providers.openai import ProviderRequestError
from system.backend.security.crypto import LiveCrypto
from system.fingerprinting.progress import observe_progress, emit_progress, emit_provider_issue
from system.frontend.demo_ui.conversation import clear_conversation, CHAT_STATE
from system.frontend.demo_ui.presentation import (
    needs_transcript_refresh, progress_message, job_error_message, status_icon, judge_error_message)


class FinalChatQOLTests(unittest.TestCase):
    def test_poll_only_rebuilds_transcript_when_needed(self):
        queued={'status':'queued'}
        waiting={'status':'running'}
        reply={**waiting,'partial_chat_turn':{'reply':'answer'}}
        collecting={**reply,'progress_method':'random_forest','progress_phase':'collecting'}
        analyzing={**collecting,'progress_phase':'identifying'}
        handoff={**analyzing,'progress_method':'harness'}
        self.assertFalse(needs_transcript_refresh(queued,waiting))
        self.assertTrue(needs_transcript_refresh(waiting,reply))
        for before,after in ((reply,collecting),(collecting,analyzing),(analyzing,handoff),(handoff,handoff)):
            self.assertFalse(needs_transcript_refresh(before,after))
        for status in ('completed','failed'):
            self.assertTrue(needs_transcript_refresh(handoff,{'status':status}))
        self.assertIn('Random Forest V3',progress_message(collecting))
        self.assertIn('Collecting',progress_message(collecting))
        self.assertIn('Analyzing',progress_message(analyzing))
        self.assertIn('Agentic Harness V3',progress_message(handoff))
        self.assertIn('Waiting',progress_message(queued))
        self.assertNotIn('Random Forest',progress_message(waiting))

    def test_clear_preserves_settings_and_credentials(self):
        state={key:'old' for key in CHAT_STATE}
        preserved={'saved_chat_settings':{'profile':'sequential_v311'},'live_token':'private','chat_scope':'same','settings_consent':True}
        state.update(preserved)
        clear_conversation(state)
        self.assertEqual(state,preserved)

    def test_compact_status_is_distinct(self):
        self.assertEqual(status_icon({'relation':'no_mismatch_detected'}),'✓')
        self.assertEqual(status_icon({'relation':'potential_mismatch'}),'⚠')
        self.assertEqual(status_icon({'relation':'unseen'}),'?')
        self.assertEqual(status_icon({},pending=True),'◷')
        self.assertEqual(status_icon({'relation':'unseen'},analysis_failed=True),'⚠')

    def test_provider_errors_are_actionable_without_raw_text(self):
        for category,expected in [('provider_rate_limited','quota'),('provider_credentials_rejected','key'),('provider_invalid_request','routing'),('provider_timeout','timed out'),('provider_connection_failed','connection'),('provider_empty_response','no usable response')]:
            message=job_error_message('PROVIDER_ERROR',category)
            self.assertIn(expected,message); self.assertIn('No automatic resubmission',message)
        self.assertIn('output token limit',job_error_message('PROVIDER_ERROR','provider_incomplete_response','MAX_TOKENS'))
        self.assertIn('blocked',job_error_message('PROVIDER_ERROR','provider_incomplete_response','SAFETY'))
        self.assertNotIn('PRIVATE',job_error_message('PROVIDER_ERROR','PRIVATE','PRIVATE'))
        self.assertNotIn('PRIVATE',judge_error_message('PRIVATE'))
        self.assertIn('GEMINI_API_KEY',judge_error_message('judge_http_401'))

    def test_clipboard_is_local_and_encodes_untrusted_unicode_exactly(self):
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            reply="こんにちは 🌟\n</script><script>alert('UNTRUSTED')</script>"
            markup=view.copy_markup(reply)
            self.assertNotIn(reply,markup); self.assertNotIn('UNTRUSTED',markup)
            encoded=re.search(r"atob\('([^']+)'\)",markup).group(1)
            self.assertEqual(base64.b64decode(encoded).decode('utf-8'),reply)
            self.assertIn('navigator.clipboard.writeText(reply)',markup)
            self.assertIn("addEventListener('click'",markup)
            self.assertNotIn('fetch(',markup)
            with patch.object(view,'st',fake):
                view.render_messages({'prompt':'question','reply':reply})
                fake.components.v1.html.assert_called_once_with(markup,height=36,scrolling=False)
                fake.markdown.assert_called_once_with(reply,unsafe_allow_html=False)

    def test_reply_markdown_and_image_guard_preserve_raw_clipboard(self):
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            with patch.object(view,'st',fake):
                reply='# Heading\n\n**Bold** and *italic*\n\n```python\nprint(1)\n```\n\n$x^2$\n\n| A | B |\n| --- | --- |\n| 1 | 2 |'
                view.render_messages({'prompt':'**literal user prompt**','reply':reply})
                fake.markdown.assert_called_once_with(reply,unsafe_allow_html=False)
                fake.text.assert_called_once_with('**literal user prompt**')
                fake.components.v1.html.assert_called_once_with(view.copy_markup(reply),height=36,scrolling=False)
                for image_reply in ('![image](https://example.invalid/pixel)', '![image][ref]\n\n[ref]: https://example.invalid/pixel', '![image]\n\n[image]: https://example.invalid/pixel'):
                    fake.reset_mock()
                    view.render_messages({'prompt':'question','reply':image_reply})
                    fake.markdown.assert_not_called()
                    fake.text.assert_any_call(image_reply)
                    fake.components.v1.html.assert_called_once_with(view.copy_markup(image_reply),height=36,scrolling=False)
                for reply in (None, '  \n'):
                    fake.reset_mock()
                    view.render_messages({'prompt':'question','reply':reply})
                    fake.markdown.assert_not_called()
                    fake.components.v1.html.assert_not_called()

    def test_observer_is_scoped_and_nonblocking(self):
        events=[]; issues=[]
        with observe_progress(lambda *v:events.append(v),issues.append):
            emit_progress('random_forest','collecting')
            emit_progress('invalid','identifying')
            with observe_progress(lambda *_: (_ for _ in ()).throw(RuntimeError('telemetry error'))):
                emit_progress('harness','identifying')
                emit_provider_issue('ignored')
            emit_progress('lora','identifying'); emit_provider_issue('example')
        emit_progress('harness','identifying'); emit_provider_issue('outside')
        self.assertEqual(events,[('random_forest','collecting'),('lora','identifying')]);self.assertEqual(issues,['example'])

    def test_store_progress_is_owner_scoped_and_terminal_cleared(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'jobs.db'; crypto=LiveCrypto(Fernet.generate_key())
            store=SqliteLiveJobStore(crypto,path)
            store.enqueue('alice','prompt','route',job_id='job',mode='live_stage2_review')
            self.assertIsNone(store.get_for_owner('job','alice')['progress_method'])
            store.claim_next('worker',mode='live_stage2_review')
            with self.assertRaises(JobStateError):store.publish_progress('job','wrong','random_forest','identifying')
            with self.assertRaises(ValueError):store.publish_progress('job','worker','UNTRUSTED','identifying')
            store.publish_progress('job','worker','random_forest','identifying')
            self.assertIsNone(store.get_for_owner('job','bob'))
            error=ProviderRequestError('provider_incomplete_response',status_code=502,message='PRIVATE')
            error.completion='MAX_TOKENS'
            store.publish_provider_issue('job','worker',error)
            other=ProviderRequestError('provider_timeout',status_code=504,message='PRIVATE')
            other.completion='PRIVATE'
            store.publish_provider_issue('job','worker',other)
            # Reopening the existing DB preserves the sanitized event and additive migration.
            reopened=SqliteLiveJobStore(crypto,path)
            running=reopened.get_for_owner('job','alice')
            self.assertEqual(running['progress_method'],'random_forest')
            self.assertEqual(running['provider_completion'],'MAX_TOKENS')
            reopened.finish('job','worker',result={'demo':True})
            done=reopened.get_for_owner('job','alice')
            self.assertIsNone(done['progress_method']); self.assertIsNone(done['progress_phase'])
            self.assertEqual(done['provider_error_category'],'provider_incomplete_response')
            self.assertNotIn('PRIVATE',json.dumps(done));self.assertNotIn(b'PRIVATE',path.read_bytes())
            with self.assertRaises(JobStateError):reopened.publish_progress('job','worker','lora','identifying')

    def test_probe_issue_propagates_from_actual_target_boundary(self):
        from system.backend.services.stage2 import NoRetryTargetClient
        from system.fingerprinting.schemas import ProbeQuestion
        issue=ProviderRequestError('provider_timeout',status_code=504,message='PRIVATE')
        def fail(_):raise issue
        seen=[]; client=NoRetryTargetClient(fail)
        with observe_progress(lambda *_:None,seen.append):
            with self.assertRaises(ProviderRequestError):client.ask(ProbeQuestion('LM-01','probe'))
            with self.assertRaises(RuntimeError):client.ask(ProbeQuestion('LM-01','probe'))
        self.assertEqual(seen,[issue])


if __name__=='__main__':unittest.main()

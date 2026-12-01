"""F7 local session and presentation regression tests; no live provider calls."""
import unittest
from unittest.mock import MagicMock, patch
import sys
import importlib
import httpx
from system.frontend.demo_ui.conversation import (bounded_history, connection_scope, sync_scope, clear_conversation, retain_turn)
from system.frontend.demo_ui.presentation import (relation_message, card_summary, difference_groups, job_error_message)
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError


def turn(prompt='question', reply='answer', relation='no_mismatch_detected'):
    return {'prompt':prompt,'reply':reply,'relation':relation,'expected':{'model_id':'known','card':None},'expected_source':'user_expectation','candidates':[]}


class SessionTests(unittest.TestCase):
    def test_connection_change_clears_transcript_and_context_but_not_settings(self):
        state={'chat_scope':'a','chat_transcript':{'x':turn()},'chat_context_turns':[turn()], 'live_job':{'status':'completed'},'saved_chat_settings':{'profile':'rf_v3'},'replay_result':{'demo':True}}
        self.assertFalse(sync_scope(state,'b',pending=True)); self.assertIn('chat_transcript',state)
        self.assertTrue(sync_scope(state,'b')); self.assertNotIn('chat_transcript',state); self.assertNotIn('chat_context_turns',state); self.assertNotIn('live_job',state)
        self.assertEqual(state['chat_scope'],'b'); self.assertIn('saved_chat_settings',state); self.assertIn('replay_result',state)

    def test_scope_ignores_profile_but_includes_route_credential_and_baseline(self):
        original=connection_scope('google','route','model',1,'secret','Provider routing ID')
        self.assertNotIn('secret',original)
        self.assertEqual(original,connection_scope('google','route','model',1,'secret','Provider routing ID'))
        for args in [('google','other','model',1,'secret','Provider routing ID'),('google','route','model',2,'secret','Provider routing ID'),('google','route','model',1,'new','Provider routing ID')]:
            self.assertNotEqual(original,connection_scope(*args))

    def test_retention_idempotent_and_failed_analysis_keeps_answer(self):
        state={'chat_submitted_job':('j','s'),'chat_pending_prompt':'question'}
        retain_turn(state,'j','s',turn(),analysis_failed=True)
        self.assertTrue(state['chat_transcript']['j']['_analysis_failed']); self.assertEqual(state['chat_context_turns'],[{'prompt':'question','reply':'answer'}])
        retain_turn(state,'j','s',turn(),analysis_failed=True)
        self.assertEqual(len(state['chat_context_turns']),1); self.assertNotIn('chat_submitted_job',state)

    def test_resumed_or_wrong_scope_never_joins_conversation(self):
        state={'chat_submitted_job':('j','s')}
        retain_turn(state,'j','wrong',turn()); retain_turn(state,'old','s',turn())
        self.assertNotIn('chat_context_turns',state); self.assertNotIn('chat_transcript',state)
        retain_turn(state,'j','s',turn(reply=None))
        self.assertNotIn('chat_context_turns',state)

    def test_history_bounds_and_clear(self):
        state={}
        for n in range(25):
            state['chat_submitted_job']=(str(n),'s'); retain_turn(state,str(n),'s',turn(str(n),'ok'))
        self.assertEqual(len(state['chat_transcript']),20); self.assertEqual([x['prompt'] for x in state['chat_context_turns']],['21','22','23','24'])
        self.assertEqual(bounded_history([turn(reply='x'*24001)]),[])
        clear_conversation(state); self.assertEqual(state,{})


class PresentationTests(unittest.TestCase):
    def test_match_is_not_verified_and_unknown_never_invents_identity(self):
        self.assertEqual(relation_message(turn())[0],'info'); self.assertIn('not verified',relation_message(turn())[2])
        self.assertIn('No individual identity',relation_message(turn(relation='unseen'))[2]); self.assertEqual(relation_message(turn(relation='novel'))[1],'Insufficient evidence')
        self.assertEqual(relation_message(turn(),pending=True)[1],'Checking model identity'); self.assertEqual(relation_message(turn(),analysis_failed=True)[1],'Analysis incomplete')

    def test_card_coverage_and_differences(self):
        self.assertEqual(card_summary(None),'Card unavailable')
        c={'domains':[{'fields':[{'value':'x'},{'value':None},{'value':'x','missing':True}]}]}
        self.assertIn('1/3',card_summary(c))
        self.assertEqual([d for d,_ in difference_groups({'changes':[{'domain':'risk'},{'domain':'evaluation'},{'domain':'risk'}]})],['evaluation','risk'])

    def test_error_messages_sanitized_no_retry(self):
        self.assertIn('worker',job_error_message('JOB_EXPIRED')); self.assertNotIn('SECRET',job_error_message('SECRET'))
        self.assertIn('No automatic resubmission',job_error_message('PROVIDER_ERROR'))
        def handler(request): return httpx.Response(401,json={'secret':'SECRET'})
        with self.assertRaises(DemoAPIError) as exc:
            DemoAPI(transport=httpx.MockTransport(handler))._request('GET','/test')
        self.assertIn('bearer token',str(exc.exception)); self.assertNotIn('SECRET',str(exc.exception))

    def test_view_plain_text_and_compact_cards(self):
        # Simulated rendering, not a browser test.
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            with patch.object(view,'st',fake),patch.object(view,'render_card') as card:
                view.show_turn(turn(prompt='<script>secret</script>',reply='[external](https://example.invalid)'),lambda m:m)
                fake.text.assert_any_call('<script>secret</script>'); fake.text.assert_any_call('[external](https://example.invalid)')
                fake.expander.assert_any_call('Expected model card',expanded=False); card.assert_called_once_with(None)
                self.assertFalse(any('unsafe_allow_html' in str(x) for x in fake.mock_calls))

    def test_authorization_reset(self):
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            settings=importlib.import_module('system.frontend.demo_ui.settings')
            state={'settings_consent':True,'settings_judge':True,'saved_chat_settings':{'profile':'rf_v2'}}
            settings.reset_authorization(state)
            self.assertFalse(state['settings_consent']); self.assertFalse(state['settings_judge']); self.assertEqual(state['saved_chat_settings']['profile'],'rf_v2')


if __name__=='__main__': unittest.main()

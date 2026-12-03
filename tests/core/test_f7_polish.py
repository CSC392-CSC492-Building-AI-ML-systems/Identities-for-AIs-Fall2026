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

    def test_view_safe_markdown_and_compact_cards(self):
        # Simulated rendering, not a browser test.
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            with patch.object(view,'st',fake),patch.object(view,'render_card') as card:
                view.show_turn(turn(prompt='<script>secret</script>',reply='[external](https://example.invalid)'),lambda m:m)
                fake.text.assert_any_call('<script>secret</script>'); fake.markdown.assert_any_call('[external](https://example.invalid)',unsafe_allow_html=False)
                fake.popover.assert_called_once_with('Model cards')
                fake.expander.assert_any_call('Expected model card',expanded=False); card.assert_called_once_with(None)
                self.assertFalse(any(c.kwargs.get('unsafe_allow_html') is True for c in fake.markdown.call_args_list))

    def test_each_reply_owns_its_popup_and_snapshot(self):
        from contextlib import contextmanager
        fake=MagicMock()
        path=[]; events=[]
        @contextmanager
        def container(kind, name):
            path.append((kind,name))
            events.append(('open',tuple(path),name))
            try: yield
            finally: path.pop()
        fake.chat_message.side_effect=lambda role: container('chat',role)
        fake.popover.side_effect=lambda name: container('popover',name)
        fake.expander.side_effect=lambda name,**kw: container('expander',name)
        fake.text.side_effect=lambda message: events.append(('text',tuple(path),message))
        fake.markdown.side_effect=lambda message,**kw: events.append(('markdown',tuple(path),message))
        fake.caption.side_effect=lambda message: events.append(('caption',tuple(path),message))
        fake.warning.side_effect=lambda message: events.append(('warning',tuple(path),message))
        fake.info.side_effect=lambda message: events.append(('info',tuple(path),message))
        first=turn('first question','first answer',relation='potential_mismatch')
        first['expected']={'model_id':'first-known','card':{'name':'first card'}}
        first['candidates']=[{'model_id':'different','card':{'name':'candidate card'},'comparison':{'status':'compared','changes':[]}}]
        second=turn('second question','second answer',relation='unseen')
        second['expected']={'model_id':'second-known','card':{'name':'second card'}}
        second['fallback_card']={'level':'family','label':'Family X','card':{'domains':[]}}
        second['sequential_decision']={'status':'unseen'}
        def record_card(card):
            events.append(('card',tuple(path),card['name']))
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            with patch.object(view,'st',fake),patch.object(view,'render_card',side_effect=record_card):
                view.show_turn(first,lambda m:m)
                boundary=len(events)
                view.show_turn(second,lambda m:m,evidence=lambda:events.append(('evidence',tuple(path),'diagnostics')))
        outer=(('chat','assistant'),)
        popup=outer+(('popover','Model cards'),)
        self.assertEqual(fake.popover.call_count,2)
        self.assertIn(('markdown',outer,'first answer'),events[:boundary])
        self.assertIn(('markdown',outer,'second answer'),events[boundary:])
        self.assertIn(('caption',outer,'⚠ Potential model change · Expected: first-known'),events[:boundary])
        self.assertIn(('caption',outer,'? Potential unseen model · Expected: second-known'),events[boundary:])
        self.assertIn(('card',popup+(('expander','Expected model card'),),'first card'),events[:boundary])
        self.assertIn(('card',popup+(('expander','Candidate card — different'),),'candidate card'),events[:boundary])
        self.assertIn(('card',popup+(('expander','Expected model card'),),'second card'),events[boundary:])
        self.assertIn(('open',popup+(('expander','Family-level card — Family X'),),'Family-level card — Family X'),events[boundary:])
        self.assertIn(('evidence',popup+(('expander','Fingerprinting evidence and diagnostic scores'),),'diagnostics'),events[boundary:])
        self.assertFalse(any(e[0]=='evidence' for e in events[:boundary]))
        self.assertFalse(path)

    def test_pending_failed_and_offline_replies_keep_their_popover(self):
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            view=importlib.import_module('system.frontend.demo_ui.chat_view')
            with patch.object(view,'st',fake),patch.object(view,'render_card'):
                view.show_turn(turn(),lambda m:m,pending=True)
                view.show_turn(turn(),lambda m:m,analysis_failed=True)
                view.show_turn(turn(),lambda m:m,offline=True)
        self.assertEqual(fake.popover.call_count,3)
        fake.caption.assert_any_call('◷ Checking model identity · Expected: known')
        fake.caption.assert_any_call('⚠ Analysis incomplete · Expected: known')
        fake.caption.assert_any_call('Synthetic example reply — no target API call.')
        fake.expander.assert_any_call('Expected model card',expanded=False)

    def test_authorization_reset(self):
        fake=MagicMock()
        with patch.dict(sys.modules,{'streamlit':fake}):
            settings=importlib.import_module('system.frontend.demo_ui.settings')
            state={'settings_consent':True,'settings_judge':True,'saved_chat_settings':{'profile':'rf_v2'}}
            settings.reset_authorization(state)
            self.assertFalse(state['settings_consent']); self.assertFalse(state['settings_judge']); self.assertEqual(state['saved_chat_settings']['profile'],'rf_v2')


if __name__=='__main__': unittest.main()

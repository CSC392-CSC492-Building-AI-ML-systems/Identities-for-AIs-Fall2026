"""Session-state regression tests; no real credentials or network."""
import unittest
from system.frontend.demo_ui.settings_state import (DRAFT,SAVED,draft,restore_widget,record_widget,clear_settings,reconcile_token)


def saved():
    return dict(profile='sequential_v311',link='Provider routing ID',routing='route',expected='known',provider='google',key='synthetic-key',judge=True,consent=True,remember=False,use_catalog=False)


def remove_widgets(state):
    # Simulate Streamlit's widget garbage collection on a different page.
    for k in list(state):
        if k.startswith('settings_'): state.pop(k)


class SettingsPersistenceTests(unittest.TestCase):
    def test_restore_saved_authorizations_on_page_return(self):
        state={SAVED:saved()}
        for _ in range(2):
            for k,v in [('settings_profile','sequential_v311'),('settings_judge',True),('settings_consent',True),('settings_remember',False),('settings_use_catalog',False),('settings_routing_google','route'),('settings_target_key_google','synthetic-key')]:
                self.assertEqual(restore_widget(state,k,None),v)
            remove_widgets(state)

    def test_unsaved_draft_survives_rerun_without_changing_saved(self):
        state={SAVED:saved()}; draft(state)
        state['settings_routing_google']='edited-route'; record_widget(state,'settings_routing_google',authorization_sensitive=True)
        state['settings_remember']=True; record_widget(state,'settings_remember')
        remove_widgets(state)
        self.assertEqual(restore_widget(state,'settings_routing_google',''),'edited-route')
        self.assertTrue(restore_widget(state,'settings_remember',False))
        self.assertFalse(restore_widget(state,'settings_consent',True))
        self.assertFalse(restore_widget(state,'settings_judge',True))
        self.assertEqual(state[SAVED],saved())

    def test_provider_specific_fields_survive_hiding(self):
        state={SAVED:saved()}; draft(state)
        for k,v in [('settings_provider','openai'),('settings_routing_openai','other-route'),('settings_target_key_openai','other-key')]:
            state[k]=v; record_widget(state,k,authorization_sensitive=True)
        remove_widgets(state)
        self.assertEqual(restore_widget(state,'settings_target_key_google',''),'synthetic-key')
        self.assertEqual(restore_widget(state,'settings_target_key_openai',''),'other-key')
        self.assertEqual(restore_widget(state,'settings_routing_openai',''),'other-route')

    def test_first_token_preserves_draft(self):
        state={}; reconcile_token(state,''); draft(state)
        for k,v in [('settings_target_key_google','draft-key'),('settings_provider','google'),('settings_expected','known'),('settings_consent',True)]:
            state[k]=v; record_widget(state,k)
        reconcile_token(state,'synthetic-token'); remove_widgets(state)
        self.assertEqual(restore_widget(state,'settings_target_key_google',''),'draft-key')
        self.assertTrue(restore_widget(state,'settings_consent',False))
        self.assertEqual(restore_widget(state,'settings_expected',None),'known')
        self.assertFalse(reconcile_token(state,'synthetic-token'))

    def test_owner_switch_clears_private_data_and_authorization(self):
        for replacement in ('other-token',''):
            state={SAVED:saved(),'live_job':{'private':True},'chat_transcript':{'private':True},'f4_notice':'private','research_job_id':'private'}
            reconcile_token(state,'first-token'); draft(state)
            state['settings_deployment']='private'; record_widget(state,'settings_deployment')
            reconcile_token(state,replacement)
            self.assertNotIn(SAVED,state)
            for k in ('live_job','chat_transcript','f4_notice','research_job_id'): self.assertNotIn(k,state)
            self.assertEqual(restore_widget(state,'settings_profile','combined_v2'),'sequential_v311')
            self.assertFalse(restore_widget(state,'settings_consent',True)); self.assertFalse(restore_widget(state,'settings_judge',True))
            self.assertEqual(restore_widget(state,'settings_target_key_google',''),'')
            self.assertIsNone(restore_widget(state,'settings_deployment',None))

    def test_temporary_unavailable_deployment_keeps_draft(self):
        state={SAVED:dict(saved(),link='Owned deployment ID',routing='owned')}
        self.assertIsNone(restore_widget(state,'settings_deployment',None,[]))
        self.assertEqual(restore_widget(state,'settings_deployment',None,['owned']),'owned')

    def test_clear_draft_and_saved(self):
        state={SAVED:saved()}; restore_widget(state,'settings_target_key_google','')
        clear_settings(state); self.assertEqual(state,{})

    def test_unchanged_control_does_not_reset_consent(self):
        state={SAVED:saved()}; restore_widget(state,'settings_profile','combined_v2')
        record_widget(state,'settings_profile',authorization_sensitive=True)
        self.assertTrue(restore_widget(state,'settings_consent',False)); self.assertTrue(restore_widget(state,'settings_judge',False))

    def test_removed_review_profile_invalidated_once(self):
        from system.frontend.demo_ui.settings_state import discard_unavailable_profile
        state={SAVED:dict(saved(),profile='review_previous')}
        available={'combined_v2','rf_v3'}
        self.assertTrue(discard_unavailable_profile(state,available))
        self.assertNotIn(SAVED,state)
        self.assertEqual(restore_widget(state,'settings_target_key_google',''),'synthetic-key')
        self.assertFalse(restore_widget(state,'settings_consent',True))
        state['settings_profile']='rf_v3';record_widget(state,'settings_profile',authorization_sensitive=True)
        state['settings_consent']=True;record_widget(state,'settings_consent')
        self.assertFalse(discard_unavailable_profile(state,available))
        self.assertEqual(restore_widget(state,'settings_profile','combined_v2'),'rf_v3')
        self.assertTrue(restore_widget(state,'settings_consent',False))

    def test_ui_only_sequential_and_old_saved_profiles_require_reauthorization(self):
        from system.frontend.demo_ui.settings_state import UI_PROFILE, UI_PROFILES, DEFAULTS, discard_unavailable_profile
        from system.backend.services.profiles import PROFILES
        self.assertEqual(UI_PROFILES, {'sequential_v311'})
        self.assertEqual(DEFAULTS['profile'], UI_PROFILE)
        self.assertEqual(set(PROFILES), {'rf_v3','harness_v3','lora_v311','sequential_v311'})
        for profile in ('rf_v3','harness_v3','lora_v311'):
            state={SAVED:dict(saved(),profile=profile)}
            self.assertTrue(discard_unavailable_profile(state,UI_PROFILES))
            self.assertNotIn(SAVED,state)
            self.assertEqual(state[DRAFT]['settings_profile'],UI_PROFILE)
            self.assertEqual(state[DRAFT]['settings_target_key_google'],'synthetic-key')
            self.assertFalse(state[DRAFT]['settings_consent'])
            self.assertFalse(state[DRAFT]['settings_judge'])

    def test_profile_coverage_matches_final_artifacts(self):
        from system.backend.services.profiles import PROFILES, profile_supported_models
        for profile in PROFILES:
            with self.subTest(profile=profile):
                supported=profile_supported_models(profile)
                self.assertEqual(len(supported),10)
                self.assertIn('gemini-3.8-flash',supported)
                self.assertNotIn('gemini-3.1-pro',supported)
                self.assertNotIn('gemini-3.1-pro-preview',supported)
                self.assertNotIn('gpt-6-luna',supported)

    def test_settings_render_restores_existing_widgets_and_draft(self):
        import importlib, sys
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        state={SAVED:saved()}; fake=MagicMock(); fake.session_state=state
        callbacks={}
        def widget(title, *, key, on_change, args, kwargs, **rest):
            callbacks[key]=(on_change,args,kwargs)
            return state[key]
        for method in ('selectbox','radio','checkbox','text_input'):
            getattr(fake,method).side_effect=widget
        fake.button.return_value=False
        catalog=SimpleNamespace(model_ids={'known'},get=lambda _:SimpleNamespace(provider='google',provider_model_id='route'))
        with patch.dict(sys.modules,{'streamlit':fake}):
            settings=importlib.import_module('system.frontend.demo_ui.settings')
            with patch.object(settings,'st',fake):
                settings.show_settings(catalog,str,'token',False)
                self.assertTrue(state['settings_judge']); self.assertTrue(state['settings_consent'])
                self.assertEqual(state['settings_target_key_google'],'synthetic-key')
                self.assertNotIn('settings_profile',callbacks)
                state['settings_routing_google']='edited-route'; cb,args,kwargs=callbacks['settings_routing_google']; cb(*args,**kwargs)
                remove_widgets(state); settings.show_settings(catalog,str,'token',False)
                self.assertEqual(state[DRAFT]['settings_profile'],'sequential_v311'); self.assertEqual(state['settings_routing_google'],'edited-route')
                self.assertEqual(state['settings_target_key_google'],'synthetic-key'); self.assertFalse(state['settings_consent'])
                self.assertEqual(state[SAVED],saved())

if __name__=='__main__': unittest.main()

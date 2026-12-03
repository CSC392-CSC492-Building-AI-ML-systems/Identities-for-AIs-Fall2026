"""Session-local settings; no target keys on disk or in registry metadata."""
import re
import streamlit as st
from .backend import DemoAPI, DemoAPIError
from .conversation import clear_conversation
from system.backend.services.profiles import PROFILES, validate_consent, profile_supported_models

from .settings_state import (DEFAULTS, DRAFT, draft, restore_widget, record_widget,
                             reset_authorization, clear_settings, discard_unavailable_profile)


def show_settings(catalog,label,token,pending):
    st.header('Chat settings')
    st.caption('Drafts and saved settings stay in this local session when you navigate. Only Save applies edits to new jobs. Entering the first developer token does not erase drafts; replacing or clearing a token removes private data and consent.')
    if pending:
        st.info('Finish the current job before changing settings. Return to Chat to monitor it.'); return
    if st.session_state.pop('reset_settings_widgets',False):
        clear_settings(st.session_state)
    saved=st.session_state.get('saved_chat_settings',DEFAULTS)
    state=st.session_state
    draft(state)

    def widget(fn, title, key, default, *, sensitive=False, choices=None, **kwargs):
        restore_widget(state,key,default,choices)
        return fn(title, key=key, on_change=record_widget,
                  args=(state,key), kwargs={'authorization_sensitive':sensitive}, **kwargs)

    if discard_unavailable_profile(state, PROFILES):
        st.warning('The saved profile is no longer enabled. Choose a replacement and save with renewed authorization.')
        saved={**saved,'profile':DEFAULTS['profile']}
    elif 'saved_chat_settings' in st.session_state:
        st.caption('Active configuration: '+PROFILES[saved['profile']][1]+' · '+saved['provider']+' / '+saved['routing'])
    else: st.info('No chat settings saved yet.')
    st.subheader('Fingerprinting')
    profile=widget(st.selectbox,'Fingerprinting method and version','settings_profile',saved['profile'],sensitive=True,choices=list(PROFILES),options=list(PROFILES),format_func=lambda p:PROFILES[p][1])
    _,_,budget,has_harness,requires_judge,_=PROFILES[profile]
    st.caption(f'Up to {budget+1} target requests: one ordinary answer and {budget} fingerprinting probes. '+('Up to one additional judge request if authorized.' if has_harness else 'No external judge.'))
    if profile.endswith(('v3','v4')) or profile.startswith('review_'): st.warning('Experimental open-set candidates: unseen recall is limited; outputs remain review-only.')
    if profile == 'lora_v311': st.warning('Experimental local LoRA: six independent probes, mean softmax, unvalidated 0.8 rejection threshold. Requires a locally cached and bound base-model revision. No external judge.')
    if profile == 'sequential_v311': st.warning('RF V3 (0.45) → Harness V3 (0.85) → LoRA V3.11 (0.65). Stops at the first qualifying candidate. Requires a bound LoRA base revision and real judge authorization.')
    if requires_judge: st.info('This Harness profile requires a worker started with --allow-live-judge and configured judge credentials. A mock judge does not identify models.')
    try:
        supported = profile_supported_models(profile)
    except (OSError, ValueError, KeyError):
        supported = None
        st.warning('Classifier identity coverage is unavailable. Check the selected artifact manifests.')

    def coverage_label(model_id):
        if supported is None:
            return label(model_id) + ' — coverage unavailable'
        return label(model_id) + (' — supported' if model_id in supported else ' — outside classifier labels')

    st.subheader('Target connection')
    st.caption('Registered targets may be outside the selected classifier’s exact identity labels. They remain available for open-set testing; registration and model cards do not imply training coverage.')
    link=widget(st.radio,'Target connection','settings_link',saved['link'],sensitive=True,options=['Provider routing ID','Owned deployment ID'])
    expected=None; owned={}
    if link=='Owned deployment ID':
        if token:
            try: owned={d['id']:d for d in DemoAPI().list_deployments(token)}
            except DemoAPIError as exc: st.error(str(exc))
        choices=list(owned)
        routing=widget(st.selectbox,'Owned deployment','settings_deployment',None,sensitive=True,choices=choices,options=choices,index=None,format_func=lambda i:f"{owned[i]['label']} ({i})")
        if routing:
            provider=owned[routing]['provider']; baseline=owned[routing].get('baseline')
            st.caption('Expected: '+coverage_label(baseline['model_id']) if baseline else 'Record a reviewed baseline first.')
            if baseline and supported is not None and baseline['model_id'] not in supported:
                st.warning('The expected identity is outside the selected classifier labels. Exact identification of this identity is not supported.')
        else: provider='openai'
    else:
        ids=sorted(catalog.model_ids, key=lambda mid: (supported is not None and mid not in supported, mid))
        expected=widget(st.selectbox,'Expected underlying model','settings_expected',None,sensitive=True,choices=ids,options=ids,index=None,format_func=coverage_label)
        if expected and supported is not None and expected not in supported:
            st.warning('The expected identity is outside the selected classifier labels. Exact identification of this identity is not supported; unseen detection is not guaranteed.')
        model=catalog.get(expected) if expected else None
        registered=bool(model and model.provider in ('openai','anthropic','google','ollama') and model.provider_model_id)
        catalog_default=bool(registered and (saved['expected']!=expected or (saved['provider']==model.provider and saved['routing']==model.provider_model_id)))
        # Do not initialize a false draft merely because a model has not been selected.
        use_catalog=widget(st.checkbox,'Use registered provider and routing ID','settings_use_catalog',catalog_default,sensitive=True) if registered else False
        if use_catalog and model and model.provider in ('openai','anthropic','google','ollama') and model.provider_model_id:
            provider=model.provider; routing=model.provider_model_id
            st.text(f'{provider}: {routing}')
        else:
            providers=['openai','anthropic','google','ollama']
            provider=widget(st.selectbox,'Target provider','settings_provider',saved['provider'],sensitive=True,choices=providers,options=providers)
            routing=widget(st.text_input,'Provider routing ID','settings_routing_'+provider,'',sensitive=True)
    key=widget(st.text_input,'Target API key','settings_target_key_'+provider,'',sensitive=True,type='password') if provider!='ollama' else ''
    st.subheader('Conversation and authorization')
    judge=widget(st.checkbox,'Authorize external judge calls and transfer of probe responses/reference examples (extra charges possible)','settings_judge',False) if has_harness else False
    consent=widget(st.checkbox,'I authorize the target requests and associated costs','settings_consent',False)
    remember=widget(st.checkbox,'Send recent chat context to this target','settings_remember',saved['remember'])
    st.caption('Saved authorizations persist when revisiting Settings. Changing target or fingerprinting configuration requires renewed consent; drafts are not applied until Save.')
    st.caption('Only the ordinary prompt includes context. Fingerprinting probes are independent. Do not enter confidential information.')
    if st.button('Save chat settings',type='primary'):
        try:
            validate_consent(profile,judge)
            if not token.strip(): raise ValueError('Enter the local bearer token in the sidebar before saving.')
            if not routing or not consent or (provider!='ollama' and not key.strip()): raise ValueError('Provide a route, target key (unless Ollama), and authorization.')
            if not re.fullmatch(r'[A-Za-z0-9._:-]{1,100}',routing.strip()) or (link=='Provider routing ID' and provider=='google' and ':' in routing): raise ValueError('Routing ID is not compatible with the current live transport.')
            if link=='Provider routing ID' and not expected: raise ValueError('Select an expected model.')
            if link=='Owned deployment ID' and not owned[routing].get('baseline'): raise ValueError('Record a reviewed baseline first.')
        except ValueError as exc: st.error(str(exc)); return
        st.session_state['saved_chat_settings']={'profile':profile,'link':link,'routing':routing.strip(),'expected':expected,'provider':provider,'key':key.strip() if provider!='ollama' else '', 'judge':judge,'consent':consent,'remember':remember,'use_catalog':use_catalog if link=='Provider routing ID' else False}
        st.success('Settings saved. Select Chat / live analysis to continue.')
    st.caption('Clearing settings also clears the displayed conversation. Stored encrypted jobs are not deleted.')
    if st.button('Clear saved settings and credentials'):
        # A callback is not needed: these widget values are cleaned up on the next page render.
        st.session_state.pop('saved_chat_settings',None)
        st.session_state.pop(DRAFT,None)
        clear_conversation(st.session_state)
        st.session_state.pop('chat_scope',None)
        st.session_state['reset_settings_widgets']=True
        st.rerun()

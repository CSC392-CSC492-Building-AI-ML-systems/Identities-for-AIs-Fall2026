"""Session-local settings; no target keys on disk or in registry metadata."""
import re
import streamlit as st
from .backend import DemoAPI, DemoAPIError
from .conversation import clear_conversation
from system.backend.services.profiles import PROFILES, validate_consent

DEFAULTS = {'profile':'combined_v2','link':'Provider routing ID','routing':'','expected':None,
            'provider':'openai','key':'','judge':False,'consent':False,'remember':True}


def reset_authorization(state):
    state['settings_consent']=False
    state['settings_judge']=False


def show_settings(catalog,label,token,pending):
    st.header('Chat settings')
    st.caption('Saved for this local Streamlit session only. Settings apply to the next message, not to running jobs.')
    if pending:
        st.info('Finish the current job before changing settings. Return to Chat to monitor it.'); return
    if st.session_state.pop('reset_settings_widgets',False):
        for k in list(st.session_state):
            if k.startswith('settings_'): st.session_state.pop(k,None)
    saved=st.session_state.get('saved_chat_settings',DEFAULTS)
    if 'saved_chat_settings' in st.session_state:
        st.caption('Active configuration: '+PROFILES[saved['profile']][1]+' · '+saved['provider']+' / '+saved['routing'])
    else: st.info('No chat settings saved yet.')
    st.subheader('Fingerprinting')
    def changed(): reset_authorization(st.session_state)
    profile=st.selectbox('Fingerprinting method and version',list(PROFILES),index=list(PROFILES).index(saved['profile']),format_func=lambda p:PROFILES[p][1],key='settings_profile',on_change=changed)
    _,_,budget,has_harness,requires_judge,_=PROFILES[profile]
    st.caption(f'Up to {budget+1} target requests: one ordinary answer and {budget} fingerprinting probes. '+('Up to one additional judge request if authorized.' if has_harness else 'No external judge.'))
    if profile.endswith('v3'): st.warning('Experimental open-set candidates: unseen recall is limited; outputs remain review-only.')
    if requires_judge: st.info('Harness-only requires a worker started with --allow-live-judge and configured judge credentials. A mock judge does not identify models.')
    st.subheader('Target connection')
    link=st.radio('Target connection',['Provider routing ID','Owned deployment ID'],index=0 if saved['link']=='Provider routing ID' else 1,key='settings_link',on_change=changed)
    expected=None; owned={}
    if link=='Owned deployment ID':
        if token:
            try: owned={d['id']:d for d in DemoAPI().list_deployments(token)}
            except DemoAPIError as exc: st.error(str(exc))
        choices=list(owned)
        routing=st.selectbox('Owned deployment',choices,index=choices.index(saved['routing']) if saved['routing'] in choices else None,format_func=lambda i:f"{owned[i]['label']} ({i})",key='settings_deployment',on_change=changed)
        if routing:
            provider=owned[routing]['provider']; baseline=owned[routing].get('baseline')
            st.caption('Expected: '+label(baseline['model_id']) if baseline else 'Record a reviewed baseline first.')
        else: provider='openai'
    else:
        ids=sorted(catalog.model_ids)
        expected=st.selectbox('Expected underlying model',ids,index=ids.index(saved['expected']) if saved['expected'] in ids else None,format_func=label,key='settings_expected',on_change=changed)
        model=catalog.get(expected) if expected else None
        use_catalog=st.checkbox('Use registered provider and routing ID',value=bool(model and model.provider and model.provider_model_id and (saved['expected']!=expected or (saved['provider']==model.provider and saved['routing']==model.provider_model_id))),key='settings_use_catalog',on_change=changed)
        if use_catalog and model and model.provider in ('openai','anthropic','google','ollama') and model.provider_model_id:
            provider=model.provider; routing=model.provider_model_id
            st.text(f'{provider}: {routing}')
        else:
            providers=['openai','anthropic','google','ollama']
            provider=st.selectbox('Target provider',providers,index=providers.index(saved['provider']),key='settings_provider',on_change=changed)
            routing=st.text_input('Provider routing ID',value=saved['routing'] if saved['link']==link and saved['provider']==provider else '',key='settings_routing_'+provider,on_change=changed)
    key=st.text_input('Target API key',value=saved['key'] if saved['provider']==provider else '',type='password',key='settings_target_key_'+provider,on_change=changed) if provider!='ollama' else ''
    st.subheader('Conversation and authorization')
    judge=st.checkbox('Authorize external judge calls and transfer of probe responses/reference examples (extra charges possible)',value=False,disabled=not has_harness,key='settings_judge') if has_harness else False
    consent=st.checkbox('I authorize the target requests and associated costs',value=False,key='settings_consent')
    remember=st.checkbox('Send recent chat context to this target',value=saved['remember'],key='settings_remember')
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
        st.session_state['saved_chat_settings']={'profile':profile,'link':link,'routing':routing.strip(),'expected':expected,'provider':provider,'key':key.strip() if provider!='ollama' else '', 'judge':judge,'consent':consent,'remember':remember}
        st.success('Settings saved. Select Chat / live analysis to continue.')
    st.caption('Clearing settings also clears the displayed conversation. Stored encrypted jobs are not deleted.')
    if st.button('Clear saved settings and credentials'):
        # A callback is not needed: these widget values are cleaned up on the next page render.
        st.session_state.pop('saved_chat_settings',None)
        clear_conversation(st.session_state)
        st.session_state.pop('chat_scope',None)
        st.session_state['reset_settings_widgets']=True
        st.rerun()

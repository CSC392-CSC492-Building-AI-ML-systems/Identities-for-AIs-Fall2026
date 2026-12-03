"""Durable, session-local settings drafts, separate from Streamlit widget state.

Widgets may be removed when navigating or changing a conditional control. Drafts
survive those removals. Only explicitly saved settings are used for live jobs.
"""
import hashlib

DRAFT = 'chat_settings_draft'
SAVED = 'saved_chat_settings'
UI_PROFILE = 'sequential_v311'
UI_PROFILES = frozenset({UI_PROFILE})
DEFAULTS = {'profile':UI_PROFILE,'link':'Provider routing ID','routing':'','expected':None,
            'provider':'openai','key':'','judge':False,'consent':False,'remember':True}


def draft(state):
    if DRAFT not in state:
        s=state.get(SAVED,DEFAULTS)
        provider=s['provider']; manual=s['link']=='Provider routing ID'
        state[DRAFT]={'settings_profile':s['profile'],'settings_link':s['link'],
                      'settings_expected':s['expected'],'settings_provider':provider,
                      'settings_deployment':None if manual else s['routing'],
                      'settings_routing_'+provider:s['routing'] if manual else '',
                      'settings_target_key_'+provider:s['key'],
                      'settings_judge':s['judge'],'settings_consent':s['consent'],
                      'settings_remember':s['remember']}
        if 'use_catalog' in s: state[DRAFT]['settings_use_catalog']=s['use_catalog']
    return state[DRAFT]


def restore_widget(state,key,default,choices=None):
    """Rehydrate before creating widget; conditional option lists can change."""
    data=draft(state)
    value=data.setdefault(key,default)
    state[key]=value if choices is None or value in choices else default
    return state[key]


def reset_authorization(state):
    data=state.get(DRAFT)
    for key in ('settings_consent','settings_judge'):
        state[key]=False
        if data is not None: data[key]=False


def discard_unavailable_profile(state, available):
    """Invalidate a saved opt-out release once, retaining connection drafts."""
    saved=state.get(SAVED)
    if not saved or saved['profile'] in available: return False
    data=draft(state)
    if data.get('settings_profile') not in available:
        data['settings_profile']=UI_PROFILE if UI_PROFILE in available else next(iter(sorted(available)))
    state.pop(SAVED,None)
    reset_authorization(state)
    return True


def record_widget(state,key,*,authorization_sensitive=False):
    data=draft(state); value=state[key]
    if data.get(key)!=value:
        data[key]=value
        if authorization_sensitive: reset_authorization(state)


def clear_settings(state):
    state.pop(SAVED,None); state.pop(DRAFT,None)
    for key in list(state):
        if key.startswith('settings_'): state.pop(key,None)


def reconcile_token(state,token):
    """First token entry preserves an unowned draft. Owner changes fail closed.

    A replacement or removal of an existing nonempty token clears owner data,
    deployment selection, target secrets and consent. Public draft choices survive.
    """
    digest=hashlib.sha256(token.encode()).hexdigest()
    empty=hashlib.sha256(b'').hexdigest()
    previous=state.get('live_token_digest')
    state['live_token_digest']=digest
    if previous==digest or previous is None: return False
    # Clear authenticated data even on first entry; keep the not-yet-owned draft.
    if previous!=empty:
        data=draft(state)
        for key in list(data):
            if key.startswith('settings_target_key_') or key=='settings_deployment': data.pop(key,None)
        data['settings_consent']=False; data['settings_judge']=False
        state.pop(SAVED,None)
        for key in list(state):
            if key.startswith('settings_'): state.pop(key,None)
    for key in list(state):
        if key==DRAFT: continue
        if key.startswith(('f4_','chat_')) or key in ('live_job','auto_poll','poll_error','resume_job','registry_preview','registry_confirm','research_job_id'):
            state.pop(key,None)
    return True

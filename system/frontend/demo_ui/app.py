"""Streamlit review prototype. Run only on localhost; no production auth."""
from pathlib import Path
import sys
import html
from system.frontend.demo_ui.settings_state import reconcile_token, discard_unavailable_profile, UI_PROFILE, UI_PROFILES
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import streamlit as st
from system.frontend.demo_ui.style import CSS
from system.frontend.demo_ui.chat_view import show_turn
from system.frontend.demo_ui.conversation import bounded_history, connection_scope, clear_conversation, sync_scope, retain_turn
from system.frontend.demo_ui.presentation import job_error_message, progress_message, needs_transcript_refresh, judge_error_message
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError
from system.frontend.demo_ui.research_view import show_research
from system.frontend.demo_ui.settings import show_settings
from system.frontend.demo_ui.registry_view import show_registry
from system.backend.services.profiles import PROFILES
from system.frontend.demo_ui.deployments import management, render_candidate_cards, card_browser
from system.backend.services.replay import load_demo_traces, analyze_demo, ROOT
from system.fingerprinting.model_catalog import ModelCatalog

st.set_page_config(page_title='Model Change Monitor',layout='wide')
st.markdown(CSS,unsafe_allow_html=True)
st.markdown('<div class="topbar"><div><div class="name">Model Change Monitor</div><div class="sub">Chat with your model and review its documentation.</div></div><div class="tag">Research prototype</div></div>',unsafe_allow_html=True)

def step(n,title):
    st.markdown(f'<div class="step"><div class="n">{n}</div><div class="t">{html.escape(title)}</div></div>',unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def traces():
    return load_demo_traces()

catalog=ModelCatalog.from_file(ROOT/'catalog/models.json')

def label(mid):
    return f'{catalog.get(mid).display_name} ({mid})' if catalog.has(mid) else mid

STATUS={'unseen':'Unseen — no individual identity (experimental)','candidate':'Unconfirmed candidate','abstained':'Abstained','error':'Execution error',
        'not_configured':'Not configured','mock_judge':'Mock judge — no real identification','handoff':'Handed off','skipped':'Skipped — earlier method selected a candidate'}

def render_evidence(result, *, token=None, provider_issue=None):
    view=result['ui_result']; st.subheader('Identification evidence')
    if provider_issue and provider_issue.get('provider_error_category'):
        st.warning('A fingerprinting probe failed. '+job_error_message('PROVIDER_ERROR',provider_issue['provider_error_category'],provider_issue.get('provider_completion')))
    if result.get('status')=='error': st.error('One or more methods failed; no confirmed identity.')
    else: st.warning('Needs review — no confirmed identity or model change.')
    if view.get('sequential_decision'):
        d=view['sequential_decision']; st.caption('Sequential outcome: '+(label(d['candidate_model_id'])+' via '+d['method'] if d['status']=='candidate' else d['status'].replace('_',' ')))
    for r in view['method_candidates']:
        a,b,c=st.columns([2,3,2])
        a.text(r['method'].replace('_',' ').title()); a.caption(r['artifact_id'] or 'No selected artifact')
        b.text(label(r['candidate_model_id']) if r['status']=='candidate' and r['candidate_model_id'] else STATUS.get(r['status'],r['status']))
        if r['status']=='candidate': b.caption('Unconfirmed candidate')
        if r['score'] is not None:
            c.text(f"{r['score']:.3f}"); c.caption(r['score_type'] or 'Raw method score')
        else: c.caption('No score')
        a.caption(f"Probes used: {len(r['probe_ids_used'])}")
        if r.get('diagnostics'):
            d=r['diagnostics']
            if 'sequence_threshold' in d: c.caption(f"Threshold: {d['sequence_threshold']:.2f} · {d['sequence_decision']}")
            if r['method']=='harness' and r['status']=='error':
                st.caption(judge_error_message(d.get('error_category')))
            st.json(d,expanded=False)
        st.divider()
    a,b,c=st.columns(3)
    a.metric('Additional probes',len([p for p in result['target_queries'] if p!='UI-INITIAL']))
    if view.get('sequential_decision'): b.text('First-pass result'); b.text(view['sequential_decision']['status'].replace('_',' '))
    else: b.text('Candidate agreement'); b.text(view['candidate_agreement'].replace('_',' '))
    c.text('Judge mode'); c.text(view['evidence']['judge'])
    st.caption('Fingerprinting profile: ' + (view['evidence'].get('fingerprint_profile') or 'Worker default / historical job'))
    if token is not None:
        st.caption('Target provider: ' + view['evidence']['target_provider'])
    st.caption('Scores have different meanings across methods. They are not calibrated confidence or verified identities.')
    baseline=view.get('baseline')
    if baseline:
        st.text(f"Pinned reviewed baseline: {baseline['model_id']} (revision {baseline['revision']})")
        st.caption('A baseline comparison is not a confirmed change. No history was automatically modified.')
    if not view.get('chat_turn'):
        render_candidate_cards(view,catalog,label,token=token,key='f4_live_candidate' if token is not None else 'f4_replay_candidate')

def render(result, *, token=None, provider_issue=None):
    turn = result['ui_result'].get('chat_turn')
    if turn:
        show_turn(turn,label,offline=result.get('mode')=='offline_replay',
                  analysis_failed=result.get('status')=='error' and turn.get('relation')=='insufficient_evidence',
                  evidence=lambda: render_evidence(result,token=token,provider_issue=provider_issue))
    else:
        if token is not None: st.info('This job predates chat results or did not request answer retention. The original answer cannot be recovered.')
        render_evidence(result,token=token,provider_issue=provider_issue)

mode=st.sidebar.radio('Page',['Chat / live analysis','Offline demonstration','Monitored deployments','Research dashboard','Model and artifact registry','Settings'],key='page')
def navigate(page):
    st.session_state['page']=page
st.sidebar.caption('Stage 1 is deferred. All classifier candidates are review-only.')
token=st.sidebar.text_input('Local development bearer token',type='password',key='live_token')
reconcile_token(st.session_state,token)
if discard_unavailable_profile(st.session_state,UI_PROFILES):
    st.sidebar.warning('Live chat now uses sequential identification only. Open Settings and save with renewed authorization.')
if mode=='Research dashboard':
    show_research(ROOT,catalog,token)
elif mode=='Monitored deployments':
    management(token,catalog,label)
elif mode=='Model and artifact registry':
    show_registry(ROOT,catalog,label)
elif mode=='Settings':
    current=st.session_state.get('live_job')
    show_settings(catalog,label,token,bool(current and current['status'] in ('queued','running')))
elif mode=='Offline demonstration':
    st.info('Recorded response replay. Real RF v2, mock Harness judge, synthetic initial reply; no external API calls. Not a live deployment or new accuracy experiment.')
    st.caption('For the repeatable demonstration: Claude Haiku 4.5 / BK4 / sample 0. Choose Claude Haiku 4.5 as the expectation for a match, or Llama 3.1 8B for a simulated mismatch.')
    step(1,'Choose a recorded trace')
    try:
        with st.spinner('Verifying registered dataset and panel…'): available=traces()
    except Exception:
        st.error('Could not verify the demo dataset. Check the registered snapshot and split.'); st.stop()
    models=sorted({t['model_id'] for t in available}); default=models.index('claude-haiku-4.5') if 'claude-haiku-4.5' in models else 0
    model=st.selectbox('Recorded source identity (not supplied to classifier)',models,index=default,format_func=label)
    people=sorted({t['persona_id'] for t in available if t['model_id']==model})
    persona=st.selectbox('Persona',people,index=people.index('BK4') if 'BK4' in people else 0)
    subset=[t for t in available if t['model_id']==model and t['persona_id']==persona]
    sample=st.selectbox('Sample index',sorted(t['sample_index'] for t in subset))
    trace=next(t for t in subset if t['sample_index']==sample)
    st.caption(f"Partition: {trace['partition']}. Recorded identity and persona are demonstration metadata only.")
    expected=st.selectbox('Expected underlying model',sorted(catalog.model_ids),index=sorted(catalog.model_ids).index('llama3.1-8b'),format_func=label,key='replay_expected')
    step(2,'Inspect the recorded responses')
    with st.expander('Six recorded probe responses'):
        for pid,answer in trace['answers'].items():
            st.text(pid); st.text(answer if answer.strip() else '[Successful blank response — retained]')
    step(3,'Run the real classifier')
    if st.button('Run offline fingerprinting',type='primary'):
        st.session_state.pop('replay_result',None)
        try:
            with st.spinner('Running Harness mock + actual RF v2…'): st.session_state['replay_result']=analyze_demo(trace,expected_model_id=expected)
        except Exception:
            st.error('Offline inference failed. Check the integrated dependencies and artifact integrity.')
    r=st.session_state.get('replay_result')
    if r:
        if (r['fixture_model_id'],r['persona_id'],r['sample_index'])!=(model,persona,sample) or (r['ui_result'].get('chat_turn') or {}).get('expected',{}).get('model_id')!=expected:
            st.info('Selection changed. Run again to see a result for this trace.')
        else:
            st.caption(f"Recorded trace: {r['fixture_model_id']} / {r['persona_id']} / {r['sample_index']}; {r['target_api_calls']} external target calls.")
            render(r)
    with st.expander('Browse repository model cards (offline, read-only)'):
        card_browser(catalog,label,key='f4_offline_catalog')
else:
    st.caption('Local development only. Cloud requests may incur charges. No automatic identity confirmation.')
    if st.sidebar.button('Check local API'):
        try:
            caps=DemoAPI().capabilities()
            if all(caps.values()): st.sidebar.success('API supports Stage 2 jobs. Worker liveness is not checked.')
            else: st.sidebar.warning('Live jobs not configured.')
        except DemoAPIError as exc: st.sidebar.error(str(exc))
    st.header('Chat with your model')
    st.caption('Chat with recent context, or turn context off for independent messages. The answer is shown as soon as it is complete; use Model cards under each reply to review its own identification details. Prompts, context and replies are stored locally in encrypted jobs. Use nonconfidential data only.')
    job=st.session_state.get('live_job'); pending=bool(job and job['status'] in ('queued','running'))
    settings=st.session_state.get('saved_chat_settings')
    if not settings:
        st.info('Configure your target and authorize sequential identification in Settings.')
        st.button('Open settings',type='primary',on_click=navigate,args=('Settings',))
        st.button('Try a credential-free demo',on_click=navigate,args=('Offline demonstration',))
        st.stop()
    profile=UI_PROFILE; link=settings['link']; routing=settings['routing']; expected=settings['expected']
    provider=settings['provider']; key=settings['key'] if provider!='ollama' else ''
    judge=settings['judge']; consent=settings['consent']; remember=settings['remember']
    owned={}
    if link=='Owned deployment ID':
        try: owned={d['id']:d for d in DemoAPI().list_deployments(token)}
        except DemoAPIError as exc: st.error(str(exc)); st.stop()
        if routing not in owned: st.error('Deployment unavailable. Update Settings.'); st.stop()
        if owned[routing]['provider'] != provider: st.error('Deployment provider changed. Update Settings.'); st.stop()
    st.caption('Fingerprinting: '+PROFILES[profile][1]+' · Target: '+provider+' / '+routing)
    st.button('Edit chat settings',disabled=pending,on_click=navigate,args=('Settings',))
    st.caption('Maximum target requests per message: '+str(PROFILES[profile][2]+1)+(' · external judge authorized' if judge else ' · no external judge'))
    baseline = (owned.get(routing, {}).get('baseline') or {}) if link=='Owned deployment ID' else {}
    scope=connection_scope(provider,routing,expected or baseline.get('model_id'),baseline.get('revision'),key,link)
    if sync_scope(st.session_state,scope,pending=pending):
        job=None; pending=False
    st.button('Clear conversation',disabled=pending,on_click=clear_conversation,args=(st.session_state,),help='Clear displayed replies and context, not settings or stored jobs. Wait for an active job to finish.')
    context=bounded_history(st.session_state.get('chat_context_turns',[])) if remember else []
    st.caption(f'{len(context)} earlier turn(s) will accompany your next message. Changing the connection, key or expected baseline starts fresh context. Clear conversation clears this display, not stored jobs.')
    if not token.strip(): st.info('Enter your local development bearer token in the sidebar before sending.')
    prompt=st.chat_input('Ask the chatbot a question…',max_chars=8000,disabled=pending or not token.strip())
    if prompt:
        if not consent: st.error('Target authorization required.')
        elif not routing: st.error('Select a deployment or enter a routing identifier.')
        elif link=='Provider routing ID' and expected is None: st.error('Select your expected model.')
        elif link=='Owned deployment ID' and not owned[routing].get('baseline'): st.error('Record an independently reviewed baseline first.')
        else:
            try:
                r=DemoAPI().submit(token=token,api_key=key,prompt=prompt,
                    routing_id=routing.strip() if link=='Provider routing ID' else None,
                    deployment_id=routing.strip() if link=='Owned deployment ID' else None,allow_live_judge=judge,provider=provider,include_chat_turn=True,expected_model_id=expected,conversation_history=context,fingerprint_profile=profile)
                st.session_state['chat_submitted_job']=(r['job_id'],scope)
                st.session_state['chat_pending_prompt']=prompt
                st.session_state.pop('poll_error',None); st.session_state['live_job']=r; st.session_state['auto_poll']=True; st.rerun()
            except DemoAPIError as exc: st.error(str(exc))
            finally: key=None
    st.subheader('Conversation')
    archive=st.session_state.get('chat_transcript',{})
    previous={k:v for k,v in archive.items() if not job or k!=job['job_id']}
    for t in previous.values():
        show_turn(t,label,analysis_failed=t.get('_analysis_failed',False))
    with st.expander('Inspect an existing job by ID (does not add conversation context)'):
        resume=st.text_input('Job ID',key='resume_job')
        if st.button('Retrieve existing job',disabled=pending):
            try:
                st.session_state['live_job']=DemoAPI().poll(resume.strip(),token)
                st.session_state.pop('chat_submitted_job',None)
                st.session_state.pop('chat_pending_prompt',None)
                st.session_state.pop('poll_error',None); st.session_state['auto_poll']=True; st.rerun()
            except DemoAPIError as exc: st.error(str(exc))
    # Render immutable reply content outside the polling fragment. The fragment
    # is deliberately small: its two-second refresh must not rebuild messages,
    # clipboard components, or model-card popovers on every tick.
    current=st.session_state.get('live_job')
    if current:
        partial=current.get('partial_chat_turn')
        if partial and current['status'] in ('running','failed'):
            show_turn(partial,label,pending=current['status']=='running',analysis_failed=current['status']=='failed')
        elif current['status'] in ('queued','running','failed') and st.session_state.get('chat_submitted_job',(None,))[0]==current['job_id']:
            with st.chat_message('user'): st.text(st.session_state.get('chat_pending_prompt',''))
        if current['status']=='failed':
            if partial: retain_turn(st.session_state,current['job_id'],scope,partial,analysis_failed=True)
            st.error(job_error_message(current.get('error_code'),current.get('provider_error_category'),current.get('provider_completion')))
            if current.get('error_code')!='PROVIDER_ERROR' and current.get('provider_error_category'):
                st.caption('A fingerprinting probe failed: '+job_error_message('PROVIDER_ERROR',current['provider_error_category'],current.get('provider_completion')))
        elif current['status']=='completed':
            turn=current['result']['ui_result'].get('chat_turn')
            if turn: retain_turn(st.session_state,current['job_id'],scope,turn,analysis_failed=current['result'].get('status')=='error' and turn.get('relation')=='insufficient_evidence')
            render(current['result'],token=st.session_state.get('live_token',''),provider_issue=current)
    if pending:
        active=st.session_state.get('auto_poll',True)
        @st.fragment(run_every=2 if active else None)
        def poll_status():
            current=st.session_state.get('live_job')
            if not current or current['status'] not in ('queued','running'):
                return
            if st.button('Pause automatic polling' if st.session_state.get('auto_poll',True) else 'Resume automatic polling'):
                st.session_state['auto_poll']=not st.session_state.get('auto_poll',True); st.rerun()
            refresh=st.button('Refresh status')
            if refresh or st.session_state.get('auto_poll',True):
                try:
                    latest=DemoAPI().poll(current['job_id'],st.session_state.get('live_token',''))
                    st.session_state.pop('poll_error',None)
                    st.session_state['live_job']=latest
                    if needs_transcript_refresh(current,latest): st.rerun()
                    current=latest
                except DemoAPIError as exc:
                    st.session_state['auto_poll']=False; st.session_state['poll_error']=str(exc); st.rerun()
            if st.session_state.get('poll_error'):
                st.warning('Status refresh failed. Check the API connection and use Refresh status. The job may still be running.')
            else:
                st.caption('◷ ' + progress_message(current))
            st.caption('Pausing status refresh does not cancel the job. No automatic resubmission.')
        poll_status()
    if current:
        with st.expander('Job details'):
            st.text(f"Job: {current['job_id']}"); st.text(f"Status at last transcript refresh: {current['status']}")
    else:
        st.caption('Submit a message or retrieve an existing job.')

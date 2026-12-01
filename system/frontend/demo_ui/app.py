"""Streamlit review prototype. Run only on localhost; no production auth."""
from pathlib import Path
import sys
import html
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import streamlit as st
from system.frontend.demo_ui.style import CSS
from system.frontend.demo_ui.chat_view import show_turn
from system.frontend.demo_ui.conversation import bounded_history, connection_scope
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError
from system.frontend.demo_ui.research_view import show_research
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
        'not_configured':'Not configured','mock_judge':'Mock judge — no real identification'}

def render_evidence(result, *, token=None):
    view=result['ui_result']; st.subheader('Identification evidence')
    if result.get('status')=='error': st.error('One or more methods failed; no confirmed identity.')
    else: st.warning('Needs review — no confirmed identity or model change.')
    for r in view['method_candidates']:
        a,b,c=st.columns([2,3,2])
        a.text(r['method'].replace('_',' ').title()); a.caption(r['artifact_id'] or 'No selected artifact')
        b.text(label(r['candidate_model_id']) if r['status']=='candidate' and r['candidate_model_id'] else STATUS.get(r['status'],r['status']))
        if r['status']=='candidate': b.caption('Unconfirmed candidate')
        if r['score'] is not None:
            c.text(f"{r['score']:.3f}"); c.caption(r['score_type'] or 'Raw method score')
        else: c.caption('No score')
        a.caption(f"Probes used: {len(r['probe_ids_used'])}")
        if r.get('diagnostics'): st.json(r['diagnostics'],expanded=False)
        st.divider()
    a,b,c=st.columns(3)
    a.metric('Additional probes',len([p for p in result['target_queries'] if p!='UI-INITIAL']))
    b.text('Candidate agreement'); b.text(view['candidate_agreement'].replace('_',' '))
    c.text('Judge mode'); c.text(view['evidence']['judge'])
    if token is not None:
        st.caption('Target provider: ' + view['evidence']['target_provider'])
    st.caption('Scores have different meanings across methods. They are not calibrated confidence or verified identities.')
    baseline=view.get('baseline')
    if baseline:
        st.text(f"Pinned reviewed baseline: {baseline['model_id']} (revision {baseline['revision']})")
        st.caption('A baseline comparison is not a confirmed change. No history was automatically modified.')
    if not view.get('chat_turn'):
        render_candidate_cards(view,catalog,label,token=token,key='f4_live_candidate' if token is not None else 'f4_replay_candidate')

def render(result, *, token=None):
    turn = result['ui_result'].get('chat_turn')
    if turn:
        show_turn(turn,label,offline=result.get('mode')=='offline_replay')
        with st.expander('Fingerprinting evidence and diagnostic scores'):
            render_evidence(result,token=token)
    else:
        if token is not None: st.info('This job predates chat results or did not request answer retention. The original answer cannot be recovered.')
        render_evidence(result,token=token)

mode=st.sidebar.radio('Page',['Chat / live analysis','Offline demonstration','Monitored deployments','Research dashboard'])
st.sidebar.caption('Stage 1 is deferred. LoRA is not selected until a validated checkpoint is available.')
if mode!='Offline demonstration':
    token=st.sidebar.text_input('Local development bearer token',type='password',key='live_token')
    token_digest=hashlib.sha256(token.encode()).hexdigest()
    if st.session_state.get('live_token_digest') != token_digest:
        for k in list(st.session_state):
            if k.startswith(('f4_', 'chat_')) or k in ('live_job','auto_poll','poll_error','resume_job'):
                st.session_state.pop(k,None)
        st.session_state['live_token_digest']=token_digest
if mode=='Research dashboard':
    show_research(ROOT,catalog,token)
elif mode=='Monitored deployments':
    management(token,catalog,label)
elif mode=='Offline demonstration':
    st.info('Recorded response replay. Real RF v2, mock Harness judge, synthetic initial reply; no external API calls. Not a live deployment or new accuracy experiment.')
    step(1,'Choose a recorded trace')
    try:
        with st.spinner('Verifying registered dataset and panel…'): available=traces()
    except Exception:
        st.error('Could not verify the demo dataset. Check the registered snapshot and split.'); st.stop()
    models=sorted({t['model_id'] for t in available}); default=models.index('claude-haiku-4.5') if 'claude-haiku-4.5' in models else 0
    model=st.selectbox('Recorded source identity (not supplied to classifier)',models,index=default,format_func=label)
    people=sorted({t['persona_id'] for t in available if t['model_id']==model})
    persona=st.selectbox('Persona',people,index=people.index('BK3') if 'BK3' in people else 0)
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
    st.warning('Local development only. Cloud target requests can incur charges (up to seven). No automatic identity confirmation. Do not submit confidential data.')
    if st.sidebar.button('Check local API'):
        try:
            caps=DemoAPI().capabilities()
            if all(caps.values()): st.sidebar.success('API supports Stage 2 jobs. Worker liveness is not checked.')
            else: st.sidebar.warning('Live jobs not configured.')
        except DemoAPIError as exc: st.sidebar.error(str(exc))
    st.header('Chat with your model')
    st.caption('Chat with recent context, or turn context off for independent messages. The answer is shown as soon as it is complete; model-card analysis follows. Prompts, context and replies are stored locally in encrypted jobs. Use nonconfidential data only.')
    step(1,'Choose expected model and connection')
    job=st.session_state.get('live_job'); pending=bool(job and job['status'] in ('queued','running'))
    link=st.radio('Target connection',['Provider routing ID','Owned deployment ID'],horizontal=True,disabled=pending)
    owned={}
    if link=='Owned deployment ID' and token:
        try: owned={d['id']:d for d in DemoAPI().list_deployments(token)}
        except DemoAPIError as exc: st.error(str(exc))
    with st.expander('Connection settings and authorization',expanded=job is None):
        if link=='Owned deployment ID':
            routing=st.selectbox('Owned deployment',list(owned),index=None,format_func=lambda i:f"{owned[i]['label']} ({i})",disabled=pending)
            if not owned: st.caption('Register a deployment on the Monitored deployments page first.')
        else: routing=st.text_input(link,disabled=pending)
        expected = None
        if link=='Provider routing ID':
            expected=st.selectbox('Expected underlying model (not the routing ID)',sorted(catalog.model_ids),index=None,format_func=label,disabled=pending)
        elif routing:
            baseline=owned[routing].get('baseline')
            st.caption('Expected: '+label(baseline['model_id']) if baseline else 'This deployment needs a reviewed baseline before chatting.')
        provider=owned[routing]['provider'] if link=='Owned deployment ID' and routing else st.selectbox('Target provider',['openai','anthropic','google','ollama'],disabled=pending)
        key=st.text_input('Target API key (leave blank for local Ollama)',type='password',disabled=pending,key='chat_target_key')
        if provider=='ollama': key='local-ollama-no-key'
        judge=st.checkbox('Authorize external judge calls and transfer of probe responses/reference examples (extra charges possible)',disabled=pending)
        consent=st.checkbox('I authorize the target requests and associated costs',disabled=pending)
        remember=st.checkbox('Send recent chat context to this target',value=True,disabled=pending)
        st.caption('Up to four previous prompt/reply pairs (24,000 characters). Context is sent only with the user message, never the additional fingerprinting probes or directly to the judge.')
        st.caption('The target key is held in this browser session on the local Streamlit server. Clear the field when finished.')
    baseline = (owned.get(routing, {}).get('baseline') or {}) if link=='Owned deployment ID' else {}
    scope=connection_scope(provider,routing,expected or baseline.get('model_id'),baseline.get('revision'),key,link)
    if not pending and st.session_state.get('chat_scope') != scope:
        st.session_state['chat_scope']=scope
        st.session_state['chat_context_turns']=[]
        st.session_state.pop('chat_submitted_job',None)
    if st.button('Start new conversation',disabled=pending):
        for name in ('chat_context_turns','chat_transcript','chat_submitted_job','chat_pending_prompt','chat_review_index','live_job','poll_error'):
            st.session_state.pop(name,None)
        st.rerun()
    context=bounded_history(st.session_state.get('chat_context_turns',[])) if remember else []
    st.caption(f'{len(context)} earlier turn(s) will accompany your next message. Changing the connection, key or expected baseline starts fresh context. New conversation clears this display, not stored jobs.')
    prompt=st.chat_input('Ask the chatbot a question…',max_chars=8000,disabled=pending)
    if prompt:
        if not consent: st.error('Target authorization required.')
        elif not routing: st.error('Select a deployment or enter a routing identifier.')
        elif link=='Provider routing ID' and expected is None: st.error('Select your expected model.')
        elif link=='Owned deployment ID' and not owned[routing].get('baseline'): st.error('Record an independently reviewed baseline first.')
        else:
            try:
                r=DemoAPI().submit(token=token,api_key=key,prompt=prompt,
                    routing_id=routing.strip() if link=='Provider routing ID' else None,
                    deployment_id=routing.strip() if link=='Owned deployment ID' else None,allow_live_judge=judge,provider=provider,include_chat_turn=True,expected_model_id=expected,conversation_history=context)
                st.session_state['chat_submitted_job']=(r['job_id'],scope)
                st.session_state['chat_pending_prompt']=prompt
                st.session_state.pop('poll_error',None); st.session_state['live_job']=r; st.session_state['auto_poll']=True; st.rerun()
            except DemoAPIError as exc: st.error(str(exc))
            finally: key=None
    step(2,'Conversation and model information')
    archive=st.session_state.get('chat_transcript',{})
    previous=[v for k,v in archive.items() if not job or k!=job['job_id']]
    if previous:
        with st.expander('Earlier messages in this session'):
            for t in previous:
                with st.chat_message('user'): st.text(t['prompt'])
                with st.chat_message('assistant'): st.text(t['reply'] if t['reply'] is not None else '[Reply unavailable]')
                st.caption('Expected: '+label(t['expected']['model_id'])+' · '+t['relation'].replace('_',' '))
        selected=st.selectbox('Review model information from an earlier message',range(len(previous)),index=None,format_func=lambda i:f'{i+1}. {previous[i]["prompt"][:60]}',key='chat_review_index')
        if selected is not None and selected < len(previous):
            show_turn(previous[selected],label,show_messages=False)
    with st.expander('Resume an existing job by ID'):
        resume=st.text_input('Job ID',key='resume_job')
        if st.button('Retrieve existing job',disabled=pending):
            try:
                st.session_state['live_job']=DemoAPI().poll(resume.strip(),token)
                st.session_state.pop('chat_submitted_job',None)
                st.session_state.pop('chat_pending_prompt',None)
                st.session_state.pop('poll_error',None); st.session_state['auto_poll']=True; st.rerun()
            except DemoAPIError as exc: st.error(str(exc))
    active=pending and st.session_state.get('auto_poll',True)
    @st.fragment(run_every=2 if active else None)
    def job_panel():
        current=st.session_state.get('live_job')
        if not current:
            st.caption('Submit a job or retrieve an existing one.'); return
        if current['status'] in ('queued','running'):
            if st.button('Pause automatic polling' if st.session_state.get('auto_poll',True) else 'Resume automatic polling'):
                st.session_state['auto_poll']=not st.session_state.get('auto_poll',True); st.rerun()
            refresh=st.button('Refresh status')
            if refresh or st.session_state.get('auto_poll',True):
                try:
                    current=DemoAPI().poll(current['job_id'],st.session_state.get('live_token',''))
                    st.session_state.pop('poll_error',None)
                    st.session_state['live_job']=current
                    if current['status'] not in ('queued','running'): st.rerun()
                except DemoAPIError as exc:
                    st.session_state['auto_poll']=False; st.session_state['poll_error']=str(exc); st.rerun()
        st.text(f"Job: {current['job_id']}"); st.text(f"Status: {current['status']}")
        if st.session_state.get('poll_error'):
            st.caption(st.session_state['poll_error'])
        partial=current.get('partial_chat_turn')
        if partial and current['status'] in ('running','failed'):
            show_turn(partial,label,pending=current['status']=='running',analysis_failed=current['status']=='failed')
        elif current['status'] in ('queued','running') and st.session_state.get('chat_submitted_job',(None,))[0]==current['job_id']:
            with st.chat_message('user'): st.text(st.session_state.get('chat_pending_prompt',''))
            st.info('Waiting for the target model to finish its answer…')
        if current['status']=='failed': st.error(f"Job failed: {current.get('error_code') or 'ANALYSIS_FAILED'}")
        elif current['status']=='completed':
            turn=current['result']['ui_result'].get('chat_turn')
            if turn:
                archive=dict(st.session_state.get('chat_transcript',{})); archive[current['job_id']]=turn
                st.session_state['chat_transcript']=dict(list(archive.items())[-20:])
                if st.session_state.get('chat_submitted_job')==(current['job_id'],scope):
                    st.session_state['chat_context_turns']=bounded_history(st.session_state.get('chat_context_turns',[])+[turn])
                    st.session_state.pop('chat_submitted_job',None)
                    st.session_state.pop('chat_pending_prompt',None)
            render(current['result'],token=st.session_state.get('live_token',''))
        else: st.caption('Job may still be running even if you stop polling. No automatic resubmission.')
    job_panel()

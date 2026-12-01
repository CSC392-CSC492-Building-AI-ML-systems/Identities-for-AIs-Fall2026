"""F4 Streamlit views. Server is authoritative for history and changes.

No candidate is used as a default for manual review. All text from cards or
server data is rendered as plain text/JSON, never as executable HTML.
"""
from __future__ import annotations
import streamlit as st
from system.frontend.demo_ui.backend import DemoAPI, DemoAPIError
from system.frontend.demo_ui.history import candidate_ids, candidate_relation, local_card


def value(v, *, missing=False):
    if missing:
        st.caption('Missing / not documented')
    elif v is None:
        st.caption('Not available')
    elif isinstance(v, (dict, list)):
        st.json(v, expanded=False)
    else:
        st.text(str(v))


def render_card(card):
    if card is None:
        st.info('No card available for this identity.')
        return
    st.text(str(card.get('name') or card.get('model_key')))
    st.caption('Repository research, not verification of the candidate identity or legal compliance. Existing cards can be incomplete or outdated.')
    domains = card.get('domains', [])
    if not domains:
        st.info('No documented domains.')
    for domain in domains:
        st.text(str(domain.get('title') or domain.get('domain')))
        st.caption(f"Retrieved: {domain.get('retrieved_at') or 'not recorded'}")
        for field in domain.get('fields', []):
            st.text(str(field.get('name') or field.get('id')))
            value(field.get('value'), missing=bool(field.get('missing')))
            if field.get('source'):
                st.caption('Source'); value(field['source'])
            st.divider()


def card_browser(catalog, label, *, token=None, choices=None, key='catalog_card'):
    """Read-only; offline uses the very same repository library as the API."""
    ids = sorted(catalog.model_ids if choices is None else set(choices) & catalog.model_ids)
    if not ids:
        st.caption('No catalog identity available for lookup.'); return
    model = st.selectbox('Reference card identity', ids, index=None, format_func=label, key=key)
    if model is None: return
    try:
        data = local_card(model, catalog=catalog) if token is None else DemoAPI().model_card(model, token)
    except Exception:
        st.error('Card lookup failed. Check repository cards or local API access.'); return
    render_card(data['card'])


def render_candidate_cards(view, catalog, label, *, token=None, key='candidate_card'):
    relation = candidate_relation(view)
    messages = {
        'matches_baseline': 'Candidate matches the pinned reviewed baseline; identity still unconfirmed.',
        'potential_mismatch': 'Potential identity mismatch with the pinned reviewed baseline. Not a confirmed change.',
        'disagreement': 'Methods disagree. No identity or model change is confirmed.',
        'insufficient_evidence': 'No comparable candidate and pinned baseline; no change determination.'}
    st.info(messages[relation])
    with st.expander('Candidate reference cards (not confirmed identity)'):
        card_browser(catalog, label, token=token, choices=candidate_ids(view), key=key)


def render_changes(changes, label):
    st.subheader('Latest reviewed comparison')
    st.caption('Only the two latest manually reviewed baseline revisions are compared. This is not an automated prediction or compliance determination.')
    if changes['status'] != 'manual_reviewed_comparison':
        st.info('At least two reviewed baselines are needed for a comparison.'); return
    a,b=st.columns(2)
    a.text(f"Before · revision {changes['before_revision']}"); a.text(label(changes['before_model_id']))
    b.text(f"After · revision {changes['after_revision']}"); b.text(label(changes['after_model_id']))
    st.text('Reviewed identity changed: ' + ('Yes' if changes['identity_change'] else 'No'))
    st.text('Reviewed family changed: ' + ('Yes' if changes['family_change'] else 'No'))
    diff=changes['card_comparison']
    if diff['status'] != 'compared':
        st.warning('A card snapshot is unavailable; card differences cannot be determined.'); return
    if not diff['changes']:
        st.info('No documented field differences in the stored snapshots. This does not establish unchanged obligations.'); return
    st.caption(f"{len(diff['changes'])} documented field/source differences")
    domains=sorted({f['domain'] for f in diff['changes']})
    for domain in domains:
        with st.expander(domain.title()):
            for field in diff['changes']:
                if field['domain'] != domain: continue
                st.text(str(field.get('name') or field['field_id']))
                st.caption(('Value/availability changed' if field['value_changed'] else 'Value unchanged') + ('; source changed' if field['source_changed'] else ''))
                a,b=st.columns(2)
                with a:
                    st.caption('Before'); value(field['before_value'], missing=field['before_missing'])
                    st.caption('Source'); value(field['before_source'])
                with b:
                    st.caption('After'); value(field['after_value'], missing=field['after_missing'])
                    st.caption('Source'); value(field['after_source'])
                st.divider()


def management(token, catalog, label):
    st.header('Monitored deployments')
    st.caption('Local reviewed history. No target API keys are stored here. Use external review evidence, not an unconfirmed candidate alone. Do not include secrets in labels or notes.')
    if not token:
        st.info('Enter your local development bearer token in the sidebar.'); return
    api=DemoAPI()
    try:
        deployments=api.list_deployments(token)
    except DemoAPIError as exc:
        st.error(str(exc)); return
    with st.expander('Register a deployment', expanded=not deployments):
        with st.form('f4_create', clear_on_submit=True):
            name=st.text_input('Deployment label', max_chars=100)
            provider=st.selectbox('Target provider',['openai','anthropic','google','ollama'])
            routing=st.text_input('Provider routing identifier', max_chars=100)
            create=st.form_submit_button('Register deployment',type='primary')
        if create:
            try:
                new=api.create_deployment(token,label=name,routing_id=routing.strip(),provider=provider)
                st.session_state['f4_notice']='Deployment registered: '+new['id']; st.rerun()
            except DemoAPIError as exc: st.error(str(exc))
    if st.session_state.get('f4_notice'):
        st.success(st.session_state.pop('f4_notice'))
    if not deployments:
        st.info('No deployments registered.'); return
    options={d['id']:d for d in deployments}
    selected=st.selectbox('Owned deployment', list(options), format_func=lambda i:f"{options[i]['label']} ({i})",key='f4_selected')
    try:
        dep=api.deployment(selected,token)
        history=api.history(selected,token)
        changes=api.changes(selected,token)
    except DemoAPIError as exc:
        st.error(str(exc)); return
    st.text(f"Routing identifier: {dep['requested_model_id']}")
    current=dep['baseline']
    # Avoid claiming a consistent comparison if another client wrote during these reads.
    if (current and (not history or current['id']!=history[-1]['id'])) or (not current and history) or (history and (changes['after_model_id']!=history[-1]['model_id'] or (len(history)>1 and changes['after_revision']!=history[-1]['revision']))):
        st.warning('History changed during loading. Refresh the page before reviewing.'); return
    if current:
        st.text(f"Latest manually reviewed baseline: {label(current['model_id'])} · revision {current['revision']}")
    else: st.info('No reviewed baseline yet.')
    with st.expander('Record a new manually reviewed baseline'):
        st.warning('This appends a new revision and snapshots any available card. It does not prove the model identity. Do not use the fingerprint score alone.')
        # Revision in the widget key resets stale approval and model selection on change.
        revision=current['revision'] if current else 0
        with st.form(f'f4_review_{selected}_{revision}',clear_on_submit=True):
            mid=st.selectbox('Independently reviewed model identity',sorted(catalog.model_ids),index=None,format_func=label,key=f'f4_mid_{selected}_{revision}')
            note=st.text_area('Evidence / review note',max_chars=500,key=f'f4_note_{selected}_{revision}')
            acknowledge=st.checkbox('I independently reviewed this identity and authorize appending a baseline revision.',key=f'f4_ack_{selected}_{revision}')
            record=st.form_submit_button('Append reviewed baseline')
        if record:
            if mid is None or not acknowledge:
                st.error('Select the independently reviewed identity and acknowledge the review.')
            else:
                try:
                    latest=api.deployment(selected,token)['baseline']
                    if (latest or {}).get('revision',0)!=revision:
                        st.error('Baseline changed. Reload and review again before submitting.')
                    else:
                        saved=api.record_baseline(selected,token,model_id=mid,review_note=note,acknowledge=acknowledge)
                        st.session_state['f4_notice']=f"Appended manually reviewed revision {saved['revision']}."; st.rerun()
                except DemoAPIError as exc: st.error(str(exc))
    render_changes(changes,label)
    st.subheader('Reviewed history')
    for record in reversed(history):
        with st.expander(f"Revision {record['revision']} · {label(record['model_id'])}"):
            st.text(record['confirmed_at']); st.text(record['review_note'])
            st.caption('Card snapshot digest'); value(record['card_snapshot_sha256'])
            render_card(record['card_snapshot'])
    st.subheader('Analysis jobs')
    try:
        jobs=api.deployment_jobs(selected,token)
        if not jobs: st.caption('No linked analysis jobs.')
        else:
            st.dataframe(jobs,hide_index=True,use_container_width=True)
            st.caption('Copy a Stage 2 job ID into Live analysis → Resume an existing job by ID. Legacy jobs may not be supported by this view.')
    except DemoAPIError:
        st.caption('Linked job listing unavailable. Reviewed history is still available.')
    with st.expander('Browse current repository cards'):
        card_browser(catalog,label,token=token,key='f4_management_card')

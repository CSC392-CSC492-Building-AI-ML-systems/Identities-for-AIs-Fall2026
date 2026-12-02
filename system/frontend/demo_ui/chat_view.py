"""Answer-first, compact, theme-native model documentation presentation."""
import streamlit as st
from .deployments import render_card, value
from .presentation import relation_message, card_summary, difference_groups


def render_messages(turn, *, offline=False):
    with st.chat_message('user'):
        st.text(turn['prompt'])
    with st.chat_message('assistant'):
        reply = turn.get('reply')
        if reply is None: st.warning('Original answer unavailable.')
        elif not reply.strip(): st.caption('The target returned a successful blank response.')
        else: st.text(reply)
        if offline: st.caption('Synthetic example reply — no target API call.')


def show_turn_summary(turn, label):
    _, title, _ = relation_message(turn, analysis_failed=turn.get('_analysis_failed', False))
    st.caption(f"{title} · Expected: {label(turn['expected']['model_id'])}")


def show_turn(turn, label, *, offline=False, pending=False, analysis_failed=False, show_messages=True):
    if show_messages:
        render_messages(turn, offline=offline)
    st.markdown('**Model information**')
    tone, title, detail = relation_message(turn, pending=pending, analysis_failed=analysis_failed)
    getattr(st, tone)(title + ' — ' + detail)
    expected = turn['expected']
    st.caption('Expected identity: ' + ('reviewed deployment baseline' if turn['expected_source']=='reviewed_baseline' else 'your stated expectation'))
    st.text(label(expected['model_id']))
    st.caption(card_summary(expected['card']))
    others = [c for c in turn['candidates'] if c['model_id'] != expected['model_id']]
    if others:
        st.markdown('**Possible current model(s)**')
        for c in others:
            st.text(label(c['model_id']))
            st.caption(card_summary(c['card']))
            diff = c['comparison']
            if diff['status'] != 'compared':
                st.warning('One or both cards unavailable; documented differences cannot be determined.')
            elif not diff['changes']:
                st.info('No documented field differences; this is not proof of unchanged obligations.')
            else:
                groups = difference_groups(diff)
                st.caption(f"{len(diff['changes'])} documented field/source differences across {len(groups)} domain(s)")
                with st.expander('Potential documented differences — '+label(c['model_id'])):
                    for domain, fields in groups:
                        st.text(domain.title())
                        for f in fields:
                            st.text(str(f.get('name') or f['field_id']))
                            st.caption(('Value or availability changed' if f['value_changed'] else 'Value unchanged')+('; source changed' if f['source_changed'] else ''))
                            # Stacked fields remain readable at narrow widths and in both themes.
                            st.caption('Expected'); value(f['before_value'],missing=f['before_missing']); value(f['before_source'])
                            st.caption('Candidate'); value(f['after_value'],missing=f['after_missing']); value(f['after_source'])
                            st.divider()
            with st.expander('Candidate card — '+label(c['model_id'])): render_card(c['card'])
    if turn.get('fallback_card'):
        render_fallback_card(turn['fallback_card'])
    with st.expander('Expected model card', expanded=pending): render_card(expected['card'])
    st.caption('Cards are repository documentation, not verified attribution or legal advice. No baseline was changed.')


def render_fallback_card(fb):
    """Family- or developer-level card when no exact model is agreed. Plain text only."""
    st.markdown('**Reference card for the unconfirmed model**')
    if fb.get('level') == 'none' or not fb.get('card'):
        st.info(str(fb.get('note') or 'No card can be attached. Needs review.'))
        return
    kind = 'Family' if fb['level'] == 'family' else 'Developer'
    st.text(f"{kind}-level card: {fb['label']} (version unknown, not a confirmed identity)")
    if fb.get('note'): st.caption(str(fb['note']))
    with st.expander(f"{kind}-level card — {fb['label']}"):
        for domain in fb['card'].get('domains', []):
            st.text(str(domain.get('title') or domain.get('domain')))
            for field in domain.get('fields', []):
                st.text(str(field.get('name') or field.get('id')))
                values = field.get('values') or []
                if not values: value(None, missing=True)
                for v in values:
                    if not field.get('same_for_all'):
                        st.caption('From: ' + ', '.join(str(m) for m in v.get('from_models', [])))
                    value(v.get('value'))
                    if v.get('source'): st.caption('Source'); value(v['source'])
                st.divider()

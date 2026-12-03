"""Answer-first, compact, theme-native model documentation presentation."""
import base64
import streamlit as st
from .deployments import render_card, value
from .presentation import relation_message, card_summary, difference_groups, status_icon


def copy_markup(reply):
    # Only base64 text enters the static local component. Never interpolate raw
    # provider output into HTML or JS. Clipboard writes require a user click.
    encoded = base64.b64encode(reply.encode('utf-8')).decode('ascii')
    return """<html><body style="margin:0;font:14px system-ui,sans-serif">
<button id="copy" type="button" style="border:1px solid #888;border-radius:6px;background:#fff;color:#333;padding:5px 10px;cursor:pointer">Copy response</button>
<span id="status" role="status" style="margin-left:8px;color:#888"></span>
<textarea id="fallback" aria-label="Response to copy" readonly style="position:fixed;left:-9999px;top:0"></textarea>
<script>
const reply = new TextDecoder().decode(Uint8Array.from(atob('""" + encoded + """'), c=>c.charCodeAt(0)));
const b=document.getElementById('copy'), status=document.getElementById('status'), t=document.getElementById('fallback');
b.addEventListener('click',async()=>{
  try { if (!navigator.clipboard) throw Error(); await navigator.clipboard.writeText(reply); status.textContent='Copied'; }
  catch(e) { t.value=reply; t.focus(); t.select(); let ok=false; try {ok=document.execCommand('copy')}catch(_){};
    if(ok){status.textContent='Copied';b.focus()}else{status.textContent='Copy unavailable here; use the answer text.';b.focus()}
  }
});
</script></body></html>"""


def render_messages(turn, *, offline=False, details=None):
    with st.chat_message('user'):
        st.text(turn['prompt'])
    with st.chat_message('assistant'):
        reply = turn.get('reply')
        if reply is None: st.warning('Original answer unavailable.')
        elif not reply.strip(): st.caption('The target returned a successful blank response.')
        else:
            # Model replies are untrusted. Native Markdown escapes raw HTML;
            # image syntax could otherwise fetch a model-selected external URL.
            # Conservatively retain literal text when an image opener appears.
            if '![' in reply:
                st.text(reply)
                st.caption('Displayed as plain text to avoid loading embedded images.')
            else:
                st.markdown(reply, unsafe_allow_html=False)
            st.components.v1.html(copy_markup(reply), height=36, scrolling=False)
        if offline: st.caption('Synthetic example reply — no target API call.')
        if details is not None:
            details()


def show_turn(turn, label, *, offline=False, pending=False, analysis_failed=False, evidence=None):
    """Keep each answer and its own review-only model information together.

    A native popover does not submit a job or fetch cards. Historical turns use
    their retained snapshots, not the currently selected identity or settings.
    """
    def details():
        _, title, _ = relation_message(turn, pending=pending, analysis_failed=analysis_failed)
        st.caption(f"{status_icon(turn,pending=pending,analysis_failed=analysis_failed)} {title} · Expected: {label(turn['expected']['model_id'])}")
        with st.popover('Model cards'):
            render_model_information(turn, label, pending=pending, analysis_failed=analysis_failed)
            if evidence is not None:
                with st.expander('Fingerprinting evidence and diagnostic scores'):
                    evidence()

    render_messages(turn, offline=offline, details=details)


def render_model_information(turn, label, *, pending=False, analysis_failed=False):
    """Full details live inside the response's popover, not the transcript."""
    tone, title, detail = relation_message(turn, pending=pending, analysis_failed=analysis_failed)
    getattr(st, tone)(title + ' — ' + detail)
    decision=turn.get('sequential_decision')
    if decision and decision['status']=='candidate':
        st.caption('Selected by '+{'random_forest':'Random Forest V3','harness':'Agentic Harness V3','lora':'LoRA V3.11'}[decision['method']])
        st.text(label(decision['candidate_model_id']))
    elif decision:
        st.caption('Sequential result: '+decision['status'].replace('_',' '))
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
    with st.expander('Expected model card', expanded=False): render_card(expected['card'])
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

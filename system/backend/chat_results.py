"""Opt-in, owner-scoped answer + reference cards; no automatic identity acceptance."""
from .cards_repository import field_changes, line_of


def safe_card(repository, model_id):
    try:
        card = repository.get(model_id)
        if isinstance(card, dict) and card.get('model_key') == model_id:
            return card
    except Exception:
        pass
    return None


def build_chat_turn(report, view, prompt, context, catalog, repository):
    expected = context['expected_model_id']
    old = context['expected_card']
    ids = sorted({r['candidate_model_id'] for r in view['method_candidates']
                  if r['status'] == 'candidate' and r['candidate_model_id'] and catalog.has(r['candidate_model_id'])})
    # A sole match can coexist with an errored/abstaining method: not verification.
    unseen = any(r['status']=='unseen' for r in view['method_candidates'])
    relation = ('unseen' if unseen and not ids else 'disagreement' if unseen and ids else
                'insufficient_evidence' if not ids else 'disagreement' if len(ids)>1 else
                'no_mismatch_detected' if ids[0]==expected else 'potential_mismatch')
    candidates = []
    for mid in ids:
        card = old if mid == expected else safe_card(repository, mid)
        diff = {'status':'same_identity','changes':[]} if mid == expected else field_changes(old,card)
        candidates.append({'model_id':mid,'family_id':catalog.get(mid).family_id,
                           'status':'available' if card is not None else 'unavailable',
                           'card':card,'comparison':diff})
    return {'prompt':prompt,'reply':report.initial_reply,
            'expected':{'model_id':expected,'card':old,'status':'available' if old is not None else 'unavailable'},
            'expected_source':context['expected_source'],'candidates':candidates,'relation':relation,
            'fallback_card':fallback_card(view, catalog, repository, ids, relation),
            'sequential_decision':view.get('sequential_decision'),
            'identity_confirmed':False}


def fallback_card(view, catalog, repository, ids, relation):
    """Card for the most specific level every answering method agrees on, when no single exact model
    is agreed: family (2+ known versions) or developer. Review-only; never a confirmed identity.
    Methods are treated equally: the harness's developer/line guess counts the same as a named candidate."""
    if relation not in ('unseen', 'disagreement', 'insufficient_evidence'):
        return None
    rows = view.get('method_candidates', [])
    developers = {catalog.get(m).developer for m in ids}
    lines = {line_of(catalog.get(m)) for m in ids}
    for row in rows:
        diag = row.get('diagnostics') or {}
        if row.get('method') == 'harness' and row.get('status') != 'mock_judge':
            if diag.get('identified_developer'): developers.add(diag['identified_developer'])
            if diag.get('identified_line'): lines.add(diag['identified_line'])
    if not developers and not lines:
        return None
    base = {'identity_confirmed': False}
    if len(developers) > 1:
        return {**base, 'level': 'none', 'label': None, 'card': None,
                'note': 'Methods disagree on the developer, so no card can be attached. Needs review.'}
    try:
        known = repository.known_models([r.get('artifact_id') for r in rows])
        card = repository.lookup(line=next(iter(lines)) if len(lines) == 1 else None,
                                 developer=next(iter(developers)) if developers else None, known=known)
    except Exception:
        return None
    if card.get('level') == 'none':
        return {**base, 'level': 'none', 'label': None, 'card': None, 'note': card.get('note')}
    return {**base, 'level': card['level'], 'label': card['label'], 'card': card, 'note': card.get('note')}

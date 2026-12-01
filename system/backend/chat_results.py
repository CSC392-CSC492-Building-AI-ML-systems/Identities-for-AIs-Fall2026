"""Opt-in, owner-scoped answer + reference cards; no automatic identity acceptance."""
from .cards_repository import field_changes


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
            'identity_confirmed':False}

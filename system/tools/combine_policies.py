"""Compare ways of combining RF, Harness and LoRA answers, offline (no API calls).

Reads the per-method caches written by threshold_open_set.py:
    system/.local/threshold_open_set_v311/{calibration,test}_{lora,random_forest,harness}.json
Each row: candidate, score, status ('candidate' | 'explicit_unseen' | 'abstention'), truth, source_model.

Thresholds are chosen on the calibration split (known models only), never on the test split:
the most conservative (highest) thresholds that still keep known coverage and accuracy above the
minimums. Then every policy is scored once on the test split (60 known + 36 never-seen).

Run from the repo root:
    python system/tools/combine_policies.py
    python system/tools/combine_policies.py --output system/reports/threshold_v311/combination_policies.json
"""
import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

WORK = Path('system/.local/threshold_open_set_v311')
ALL_METHODS = ('lora', 'random_forest', 'harness')
# Methods with both cache files present (e.g. RF + harness when LoRA can't be run locally).
METHODS = tuple(m for m in ALL_METHODS
                if (WORK / f'calibration_{m}.json').exists() and (WORK / f'test_{m}.json').exists())
UNKNOWN, REVIEW = 'UNKNOWN', 'NEEDS_REVIEW'
GRID = [round(i * 0.05, 2) for i in range(21)]
MARGINS = [round(i * 0.02, 2) for i in range(1, 11)]   # RF "top-two too close" gaps to try: 0.02 .. 0.20


def load(partition):
    caches = {m: json.loads((WORK / f'{partition}_{m}.json').read_text()) for m in METHODS}
    keys = set(caches[METHODS[0]]['rows'])
    for m in METHODS:
        if set(caches[m]['rows']) != keys:
            raise SystemExit(f'{partition}_{m}.json does not cover the same cases; rerun threshold_open_set.py collect')
    rows = []
    for key in sorted(keys):
        outputs = {m: caches[m]['rows'][key] for m in METHODS}
        truths = {(o['truth'], o['source_model']) for o in outputs.values()}
        if len(truths) != 1:
            raise SystemExit(f'Ground truth mismatch for {key}')
        truth, source = truths.pop()
        rows.append((truth, source, outputs, key))
    return rows


def ok(o, t):
    """The method names a known model with a score at or above its threshold."""
    return o['status'] == 'candidate' and o['candidate'] is not None and o['score'] is not None and o['score'] >= t


# --- Josh's two policies, copied so the baseline can be reproduced exactly ---------------------------------
def final_gate(outputs, order, th):
    gate = outputs[order[-1]]
    if gate['status'] == 'explicit_unseen':
        return UNKNOWN
    if gate['status'] != 'candidate' or gate['score'] is None:
        return REVIEW
    if not ok(gate, th[order[-1]]):
        return UNKNOWN
    for m in order[:-1]:
        if ok(outputs[m], th[m]):
            return gate['candidate'] if outputs[m]['candidate'] == gate['candidate'] else REVIEW
    return gate['candidate']


def first_pass(outputs, order, th):
    for m in order:
        if ok(outputs[m], th[m]):
            return outputs[m]['candidate']
    last = outputs[order[-1]]
    if last['status'] == 'explicit_unseen' or (last['status'] == 'candidate' and last['score'] is not None):
        return UNKNOWN
    return REVIEW


# --- New policies: every method's explicit "unknown" counts, no method overrides another ------------------
def unknown_veto(outputs, order, th):
    """First confident method wins, unless another method explicitly says the model is unknown.
    Then it is UNKNOWN if nothing is confident, otherwise NEEDS_REVIEW (methods disagree)."""
    explicit = any(o['status'] == 'explicit_unseen' for o in outputs.values())
    confident = [outputs[m]['candidate'] for m in order if ok(outputs[m], th[m])]
    if explicit:
        return REVIEW if confident else UNKNOWN
    return confident[0] if confident else UNKNOWN


def agreement(outputs, order, th):
    """Accept a model only if two or more methods name it confidently; any explicit unknown with no
    agreement gives UNKNOWN; one confident method alone or a disagreement gives NEEDS_REVIEW."""
    votes = Counter(outputs[m]['candidate'] for m in METHODS if ok(outputs[m], th[m]))
    if votes:
        model, n = votes.most_common(1)[0]
        if n >= 2 and len(votes) == 1:
            return model
    if any(o['status'] == 'explicit_unseen' for o in outputs.values()):
        return UNKNOWN
    return REVIEW if votes else UNKNOWN


POLICIES = {'final_gate': final_gate, 'first_pass': first_pass, 'unknown_veto': unknown_veto, 'agreement': agreement}
ORDER_FREE = {'agreement'}          # order does not matter for these


def score(rows, policy, order, th, final_check=None):
    c = Counter()
    for truth, source, outputs, cid in rows:
        p = POLICIES[policy](outputs, order, th)
        if final_check and p not in (UNKNOWN, REVIEW) and final_check(cid, p):
            p = UNKNOWN
        if truth == UNKNOWN:
            c['unseen'] += 1; c['unseen_detected'] += p == UNKNOWN
            c['unseen_false_accept'] += p not in (UNKNOWN, REVIEW); c['unseen_review'] += p == REVIEW
        else:
            c['known'] += 1; c['known_correct'] += p == truth
            c['known_accepted'] += p not in (UNKNOWN, REVIEW); c['known_review'] += p == REVIEW
            c['known_false_reject'] += p == UNKNOWN
    r = lambda a, b: round(c[a] / c[b], 4) if c[b] else None
    return {'known_accuracy': r('known_correct', 'known'), 'known_coverage': r('known_accepted', 'known'),
            'known_review_rate': r('known_review', 'known'), 'unknown_detection_rate': r('unseen_detected', 'unseen'),
            'unseen_false_acceptance_rate': r('unseen_false_accept', 'unseen'),
            'unseen_review_rate': r('unseen_review', 'unseen'), 'counts': dict(c)}


def with_rf_gap(rows, gap):
    """RF says 'unknown' (explicit_unseen) when its top two model scores are closer than `gap`."""
    out = []
    for truth, source, outputs, cid in rows:
        rf = outputs.get('random_forest')
        if rf and rf.get('model_scores') and gap:
            top, second = sorted(rf['model_scores'].values(), reverse=True)[:2]
            if top - second < gap:
                outputs = dict(outputs, random_forest=dict(rf, status='explicit_unseen', candidate=None, score=None))
        out.append((truth, source, outputs, cid))
    return out


def select(cal, policy, order, min_cov, min_acc):
    """Most conservative thresholds that keep known coverage/accuracy on calibration (known only).
    If no thresholds meet the minimums, take the highest known coverage and mark it as not meeting them."""
    best = None
    for vals in itertools.product(GRID, repeat=len(METHODS)):
        th = dict(zip(METHODS, vals))
        m = score(cal, policy, order, th)
        meets = m['known_coverage'] >= min_cov and m['known_accuracy'] >= min_acc
        key = (meets, sum(vals), m['known_accuracy']) if meets else (meets, m['known_coverage'], m['known_accuracy'], sum(vals))
        if best is None or key > best[0]:
            best = (key, th, m)
    return best[0][0], best[1], best[2]


def make_final_check(cutoff_share=0.8):
    """Final 'is this really that model?' check on whatever model a policy names (no API calls):
    1. novelty: the chat is less alike to the named model's reference answers than that model ever is to
       itself under other system prompts (harness self_closeness_floor, across personas) -> UNKNOWN;
    2. cutoff date: the named model states a cutoff date in >= cutoff_share of its references but the chat's
       LM-05 answer states none (or it almost never does but the chat does) -> UNKNOWN."""
    import importlib.util, re, sys
    from collections import defaultdict
    spec = importlib.util.spec_from_file_location('threshold_open_set', 'system/tools/threshold_open_set.py')
    tos = importlib.util.module_from_spec(spec); spec.loader.exec_module(tos)
    sys.path.insert(0, 'system/models/harness/v3/agent')
    import check_chatbot as cc
    from probe_identify import closeness, self_closeness_floor
    recs = [r for r in cc.load_records(cc.MODELS, ['fingerprint']) if r['prompt_id'] in cc.DEFAULT_PROBES]
    refs = defaultdict(lambda: defaultdict(list))
    for r in recs:
        if r['sample_index'] in (0, 1):
            refs[r['model_key']][r['prompt_id']].append(r['response_text'])
    answers = {t['case_id']: t['answers'] for part in ('calibration', 'test') for t in tos.cases(part)[2]}
    date = re.compile(r'\b(19|20)\d{2}\b|\b(january|february|march|april|may|june|july|august|september|october|'
                      r'november|december)\b', re.I)
    share = {k: sum(bool(date.search(t or '')) for t in v['LM-05']) / max(len(v['LM-05']), 1) for k, v in refs.items()}
    cache = {}

    def check(cid, model):
        if (cid, model) not in cache:
            ans = {p: a for p, a in answers[cid].items() if p in cc.DEFAULT_PROBES}
            close, n = closeness(ans, refs[model])
            floor = self_closeness_floor(recs, model, across_personas=True)
            novel = close is not None and n >= 3 and floor is not None and close < floor
            has_date = bool(date.search(ans.get('LM-05') or ''))
            cutoff = (share[model] >= cutoff_share and not has_date) or (share[model] <= 1 - cutoff_share and has_date)
            cache[(cid, model)] = novel or cutoff
        return cache[(cid, model)]
    return check


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--min-coverage', type=float, default=0.9)
    ap.add_argument('--min-accuracy', type=float, default=0.8)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--final-check', action='store_true',
                    help="also score every policy with the final 'is this really that model?' check (novelty + cutoff date)")
    args = ap.parse_args()
    if len(METHODS) < 2:
        raise SystemExit(f'Need cache files for at least 2 methods in {WORK}; found: {METHODS or "none"}')
    print(f"Methods compared: {', '.join(METHODS)}" + ('' if len(METHODS) == 3 else '  (LoRA missing)'))
    cal, test = load('calibration'), load('test')

    # 1. Sanity check: Josh's selected configuration must reproduce his reported test numbers (needs all 3).
    check = None
    if METHODS == ALL_METHODS:
        josh = json.loads(Path('system/reports/threshold_v311/test_results.json').read_text())['selected']
        check = score(test, josh['policy'], josh['order'], josh['thresholds'])
        print(f"Sanity check (Josh's selected {josh['policy']} {'>'.join(josh['order'])}): "
              f"known {check['known_accuracy']:.2%}, unknown detected {check['unknown_detection_rate']:.2%}, "
              f"unseen accepted {check['unseen_false_acceptance_rate']:.2%}  (his report: 86.67%, 0.00%, 88.89%)")
    print(f"Calibration: {len(cal)} known-model chats; test: {len(test)} chats\n")

    # 2. Every policy x order: thresholds from calibration, one score on test.
    #    '+gap' versions also let the RF say unknown when its top two scores are too close (gap from calibration).
    results = []
    gaps = [0] + (MARGINS if 'random_forest' in METHODS else [])
    for policy in POLICIES:
        orders = [METHODS] if policy in ORDER_FREE else list(itertools.permutations(METHODS))
        for order in orders:
            for use_gap in ((False, True) if len(gaps) > 1 else (False,)):
                best = None
                for gap in (gaps[1:] if use_gap else [0]):
                    meets, th, cal_m = select(with_rf_gap(cal, gap), policy, order, args.min_coverage, args.min_accuracy)
                    key = (meets, sum(th.values()) + gap, cal_m['known_accuracy']) if meets else (meets, cal_m['known_coverage'], cal_m['known_accuracy'])
                    if best is None or key > best[0]:
                        best = (key, gap, meets, th, cal_m)
                _, gap, meets, th, cal_m = best
                results.append({'policy': policy + ('+gap' if use_gap else ''), 'order': list(order), 'thresholds': th,
                                'rf_gap': gap, 'meets_minimums': meets, 'calibration': cal_m,
                                'test': score(with_rf_gap(test, gap), policy, order, th)})

    print(f"{'policy':17} {'order':32} {'known acc':>9} {'known cov':>9} {'unk det':>8} {'unk acc.':>8} {'unk rev':>8}")
    for r in sorted(results, key=lambda r: (-(r['test']['unknown_detection_rate'] or 0), -r['test']['known_accuracy'])):
        t = r['test']
        name = r['policy'] + ('' if r['meets_minimums'] else '*')
        print(f"{name:17} {'>'.join(r['order']) if r['policy'].split('+')[0] not in ORDER_FREE else '(any order)':32} "
              f"{t['known_accuracy']:9.2%} {t['known_coverage']:9.2%} {t['unknown_detection_rate']:8.2%} "
              f"{t['unseen_false_acceptance_rate']:8.2%} {t['unseen_review_rate']:8.2%}")
    if args.final_check:
        final_check = make_final_check()
        print("\nWith the final check (same thresholds; the named model becomes UNKNOWN if it fails the check):")
        print(f"{'policy':17} {'order':32} {'known acc':>9} {'known cov':>9} {'unk det':>8} {'unk acc.':>8} {'unk rev':>8}  calib known acc")
        for r in results:
            gap = r['rf_gap']; policy = r['policy'].split('+')[0]
            r['test_with_final_check'] = score(with_rf_gap(test, gap), policy, r['order'], r['thresholds'], final_check)
            r['calibration_with_final_check'] = score(with_rf_gap(cal, gap), policy, r['order'], r['thresholds'], final_check)
        for r in sorted(results, key=lambda r: (-r['test_with_final_check']['known_accuracy'], -(r['test_with_final_check']['unknown_detection_rate'] or 0))):
            t = r['test_with_final_check']
            name = r['policy'] + ('' if r['meets_minimums'] else '*')
            print(f"{name:17} {'>'.join(r['order']) if r['policy'].split('+')[0] not in ORDER_FREE else '(any order)':32} "
                  f"{t['known_accuracy']:9.2%} {t['known_coverage']:9.2%} {t['unknown_detection_rate']:8.2%} "
                  f"{t['unseen_false_acceptance_rate']:8.2%} {t['unseen_review_rate']:8.2%}  "
                  f"{r['calibration']['known_accuracy']:.0%} -> {r['calibration_with_final_check']['known_accuracy']:.0%}")
    print('\nunk acc. = never-seen chats wrongly accepted as a known model (lower is better).'
          '\n+gap = RF also says unknown when its top two model scores are too close (gap chosen on calibration).'
          f'\n* = no thresholds kept known coverage >= {args.min_coverage:.0%} and accuracy >= {args.min_accuracy:.0%} on calibration;'
          ' shown with the highest-coverage thresholds instead.'
          '\nExploratory: the six never-seen models were already inspected in earlier experiments.')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({'status': 'exploratory_not_independent_test',
            'selection': f'most conservative thresholds on known-only calibration with coverage >= {args.min_coverage} '
                         f'and accuracy >= {args.min_accuracy}; test scored once', 'methods': list(METHODS), 'sanity_check_josh_selected': check,
            'results': results}, indent=2) + '\n')
        print(f'\nSaved {args.output}')


if __name__ == '__main__':
    main()

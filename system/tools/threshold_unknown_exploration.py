"""Exploratory model-disjoint rejection tuning using existing cached predictions.
Place next to threshold_open_set.py under system/tools; run from repository root.
No model inference, provider calls or original cache modifications.
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import threshold_open_set as old


def validate(cal_ids, test_ids):
    for m in old.METHODS:
        a, b = cal_ids[m], test_ids[m]
        ignore = {'partition', 'case_ids', 'datasets'}
        if {k:v for k,v in a.items() if k not in ignore} != {k:v for k,v in b.items() if k not in ignore}:
            raise ValueError(f'Artifact or inference configuration changed: {m}')
        if a['datasets'][old.KNOWN_DATA] != b['datasets'][old.KNOWN_DATA] or set(a['case_ids']) & set(b['case_ids']):
            raise ValueError('Calibration/test overlap or dataset changed')


def run(cal, test, min_coverage, min_accuracy, step=.05):
    methods = old.METHODS
    labels = sorted(old.KNOWN) + [old.UNKNOWN, old.REVIEW]
    code = {k:i for i,k in enumerate(labels)}
    unknown, review = code[old.UNKNOWN], code[old.REVIEW]
    known_test = [r for r in test if r[0] != old.UNKNOWN]
    unseen = [r for r in test if r[0] == old.UNKNOWN]
    sources = sorted({r[1] for r in unseen})
    if set(sources) != old.UNSEEN or not cal or not known_test:
        raise ValueError('Missing known calibration, known test, or unseen source coverage')
    rows = cal + unseen + known_test
    ncal = len(cal)
    truth = np.array([code[r[0]] for r in rows])
    source = np.array([r[1] for r in rows])
    uc = np.arange(len(rows)) < ncal + len(unseen)
    u_mask = (truth == unknown) & uc
    # Thresholds on different classifiers are separate raw score cutoffs, not probabilities of correctness.
    grid = np.linspace(0, 1, round(1/step)+1)
    settings = np.array(list(itertools.product(grid, repeat=3)))
    predictions = {}
    qualifies = {}
    candidates = {}
    status_candidate, status_unseen = {}, {}
    for j,m in enumerate(methods):
        rs = [r[2][m] for r in rows]
        candidates[m] = np.array([code.get(r['candidate'], review) for r in rs])
        status_candidate[m] = np.array([r['status']=='candidate' and r['candidate'] is not None and r['score'] is not None for r in rs])
        status_unseen[m] = np.array([r['status']=='explicit_unseen' for r in rs])
        scores = np.array([r['score'] if r['score'] is not None else -1. for r in rs])
        qualifies[m] = status_candidate[m][None,:] & (scores[None,:] >= settings[:,j,None])
    orders = [o for o in itertools.permutations(methods) if o[-1] != 'lora']
    for order in orders:
        first, second, last = order
        gate_candidate = candidates[last][None,:]
        gate_unknown = status_unseen[last][None,:] | (status_candidate[last][None,:] & ~qualifies[last])
        nominee = np.where(qualifies[first], candidates[first][None,:], np.where(qualifies[second], candidates[second][None,:], -1))
        agree = (nominee == -1) | (nominee == gate_candidate)
        predictions[order] = np.where(gate_unknown, unknown, np.where(qualifies[last] & agree, gate_candidate, review)).astype(np.int8)

    def select(dev_sources):
        mask = u_mask & np.isin(source, dev_sources)
        if not mask.any(): raise ValueError('No development unseen rows')
        best, best_key = None, None
        for order, p in predictions.items():
            ka = (p[:,:ncal] == truth[:ncal]).mean(axis=1)
            cov = (p[:,:ncal] < unknown).mean(axis=1)
            ud = (p[:,mask] == unknown).mean(axis=1)
            fa = (p[:,mask] < unknown).mean(axis=1)
            objective = (ka + ud)/2
            ix = np.flatnonzero((ka >= min_accuracy - 1e-12) & (cov >= min_coverage - 1e-12))
            if not len(ix): continue
            final_col = methods.index(order[-1])
            # Max balanced accuracy, fewer false accepts, then known accuracy and coverage.
            j = max(ix.tolist(), key=lambda i:(objective[i], -fa[i], ka[i], cov[i], settings[i,final_col], -settings[i].sum()))
            key = (objective[j], -fa[j], ka[j], cov[j], settings[j,final_col], -settings[j].sum())
            if best_key is None or key > best_key:
                ts = dict(zip(methods, map(float, settings[j])))
                dev = cal + [r for r in unseen if r[1] in dev_sources]
                best = {'policy':'final_gate','order':list(order),'thresholds':ts,
                        'development_metrics':old.evaluate(dev, order, ts, 'final_gate')}
                best_key = key
        if best is None:
            raise ValueError('No feasible final-gate configuration; lower --min-coverage or --min-known-accuracy explicitly')
        return best

    folds = []
    for held in sources:
        dev_sources = [s for s in sources if s != held]
        choice = select(dev_sources)
        holdout = [r for r in unseen if r[1] == held]
        m = old.evaluate(known_test + holdout, choice['order'], choice['thresholds'], choice['policy'], True)
        folds.append({'held_out_identity':held, 'development_unseen_identities':dev_sources,
                      'selected':choice,'metrics':m})
        print(f'{held}: {" -> ".join(choice["order"])} | known accuracy {m["known_accuracy"]:.1%} | unseen recall {m["unknown_detection_rate"]:.1%} | unseen false accept {m["unseen_false_acceptance_rate"]:.1%}', flush=True)
    n = sum(f['metrics']['counts']['unseen'] for f in folds)
    summary = {'unseen_cases':n,
               'unknown_detection_rate':sum(f['metrics']['counts']['unseen_detected'] for f in folds)/n,
               'unseen_false_acceptance_rate':sum(f['metrics']['counts']['unseen_false_accept'] for f in folds)/n,
               'unseen_review_rate':sum(f['metrics']['counts']['unseen_review'] for f in folds)/n,
               'mean_known_test_accuracy_across_folds':sum(f['metrics']['known_accuracy'] for f in folds)/len(folds),
               'mean_known_test_coverage_across_folds':sum(f['metrics']['known_coverage'] for f in folds)/len(folds)}
    choice = select(sources)
    return {'status':'exploratory_not_independent_test','constraints':{'min_known_calibration_coverage':min_coverage,'min_known_calibration_accuracy':min_accuracy,'grid_step':step},
            'objective':'maximize mean of known exact accuracy and unseen rejection recall, then minimize unseen false acceptance, under known calibration constraints',
            'cross_validation_summary':summary,'folds':folds,
            'provisional_configuration_all_six_unseen_used_for_tuning':choice,
            'provisional_known_test_metrics':old.evaluate(known_test, choice['order'], choice['thresholds'], choice['policy']),
            'limitations':['Previously inspected test predictions repurposed as exploratory development data; fresh independent unseen model identities needed for final validation.',
                           'Cross-validation holds out a whole unseen identity in each fold; prior inspection of aggregate and per-model test results means this is not an untouched evaluation.',
                           'Known test cohort is repeated across folds; mean known metrics are not independent samples.',
                           'NEEDS_REVIEW is separate from UNKNOWN and is not a correct rejection.',
                           'First seven Harness calibration predictions reportedly used a different max_tokens budget; standardize for final results.',
                           'LoRA six-probe averaging and reconstructed base revision must match integration; persona split may overlap LoRA training.']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--min-coverage',type=float,default=.9)
    p.add_argument('--min-known-accuracy',type=float,default=.8)
    args=p.parse_args()
    if not all(0 <= x <= 1 for x in (args.min_coverage,args.min_known_accuracy)):
        p.error('Constraints must be between 0 and 1')
    cal, ci=old.load_predictions('calibration')
    test, ti=old.load_predictions('test')
    validate(ci,ti)
    result=run(cal,test,args.min_coverage,args.min_known_accuracy)
    result['calibration_identities']=ci;result['test_identities']=ti
    output=old.WORK/'unknown_exploration.json'
    old.write(output,result)
    print(json.dumps({k:result[k] for k in ('cross_validation_summary','provisional_configuration_all_six_unseen_used_for_tuning','provisional_known_test_metrics')},indent=2))
    print(f'Saved {output}')

if __name__=='__main__':
    main()

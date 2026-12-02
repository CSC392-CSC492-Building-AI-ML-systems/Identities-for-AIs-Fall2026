"""Offline open-set replay. Run from repo root. No target calls or artifact changes.
Real Harness calls require explicit consent and a case budget. Test identities
are never used by sweep. Local cache contains scores/labels, not response text.
"""
import argparse
import hashlib
import itertools
import json
import math
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path.cwd() / 'system'
WORK = ROOT / '.local' / 'threshold_open_set_v311'
ADAPTER = ROOT / '.local' / 'lora_v311_submission'
BASE = 'Qwen/Qwen2.5-1.5B'
# Prior experiment's reconstructed revision, not confirmed by the training notebook.
DEFAULT_REVISION = '8faed761d45a263340a0528343f099c05c9a4323'
KNOWN_DATA = 'collector_raw/retrain-2026-12-01-known'
UNSEEN_DATA = 'collector_raw/retrain-2026-12-01-unseen'
SPLIT = 'six_probe_persona_v1'
METHODS = ('lora', 'random_forest', 'harness')
KNOWN = {'claude-haiku-4.5', 'claude-sonnet-5.5', 'gemini-3.8-flash', 'gemma3-4b',
         'gpt-5.6-luna', 'gpt-5.6-terra', 'llama3.1-8b', 'llama3.2-3b', 'qwen3-8b', 'qwen3.5-9b'}
UNSEEN = {'claude-haiku-5.5', 'gemma3-1b', 'gpt-6-luna', 'gpt-6.1-terra', 'llama3.2-1b', 'qwen2.5-3b'}
UNKNOWN = 'UNKNOWN'
REVIEW = 'NEEDS_REVIEW'
VERSION = 1


def read(path):
    return json.loads(path.read_text())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')
    tmp.replace(path)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def cases(partition):
    sys.path.insert(0, str(ROOT))
    from fingerprinting.onboarding import artifacts as a, datasets as d
    from fingerprinting.training.random_forest import load_traces
    reg = a.existing(ROOT)
    ids = [KNOWN_DATA] if partition == 'calibration' else [KNOWN_DATA, UNSEEN_DATA]
    traces, infos = [], {}
    for did in ids:
        info = d.inspect_snapshot(ROOT, did, SPLIT)
        infos[did] = info
        expected = KNOWN if did == KNOWN_DATA else UNSEEN
        if info['split_algorithm'] != d.PANEL_ALGORITHM or set(info['partitions'][partition]['models']) != expected:
            raise ValueError(f'Unexpected dataset coverage or split: {did}')
        if did == UNSEEN_DATA and info.get('usage') != 'evaluation_only':
            raise ValueError('Unseen snapshot must be evaluation_only')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'cases.jsonl'
            d.export(ROOT, did, SPLIT, partition, path)
            rows = load_traces(path, info['probe_pool'], info['prompt_set_version'])
        for t in rows:
            t['case_id'] = '|'.join([t['model_id'], t['persona_id'], str(t['sample_index'])])
            t['truth'] = t['model_id'] if did == KNOWN_DATA else UNKNOWN
        traces.extend(rows)
    first = infos[KNOWN_DATA]
    for info in infos.values():
        if any(info[k] != first[k] for k in ('probe_pool', 'prompt_set_version', 'persona_partitions')):
            raise ValueError('Known/unseen probe panels or persona splits differ')
    groups = {m: [t for t in traces if t['model_id'] == m] for m in sorted({t['model_id'] for t in traces})}
    traces = [g[i] for i in range(max(map(len, groups.values()))) for g in groups.values() if i < len(g)]
    if len({t['case_id'] for t in traces}) != len(traces):
        raise ValueError('Duplicate case IDs')
    return reg, infos, traces


def identity_for(args, reg, infos, traces):
    method = args.method
    identity = {'version': VERSION, 'partition': args.partition, 'method': method,
                'datasets': {k: {p: v[p] for p in ('dataset_manifest_sha256', 'split_manifest_sha256')} for k, v in infos.items()},
                'probe_pool': infos[KNOWN_DATA]['probe_pool'], 'prompt_set_version': infos[KNOWN_DATA]['prompt_set_version'],
                'case_ids': [t['case_id'] for t in traces]}
    if method == 'lora':
        mapping = read(ADAPTER / 'labels.json')
        if set(mapping) != KNOWN or sorted(mapping.values()) != list(range(10)):
            raise ValueError('Expected the ten-class V3.11 adapter')
        cfg = read(ADAPTER / 'adapter_config.json')
        if cfg.get('base_model_name_or_path') != BASE or cfg.get('task_type') != 'SEQ_CLS':
            raise ValueError('Unexpected LoRA adapter configuration')
        identity.update(artifact='local_lora_v311', labels=sorted(mapping, key=mapping.get),
                        base_revision=args.base_revision, aggregation='mean_softmax_nonblank_probes', max_tokens=512,
                        files={p.name: digest(p) for p in sorted(ADAPTER.iterdir()) if p.is_file()})
    else:
        aid = args.rf_artifact if method == 'random_forest' else 'harness/v3'
        manifest = reg.get(aid)
        if not reg.readiness(aid).ready:
            raise ValueError(f'Artifact not ready: {aid}')
        if set(manifest.supported_models) != KNOWN:
            raise ValueError(f'Wrong known labels: {aid}')
        info = infos[KNOWN_DATA]
        p = manifest.provenance
        if (p.get('training_dataset_id') != KNOWN_DATA or p.get('split_id') != SPLIT or
            any(p.get(k) != info[k] for k in ('dataset_manifest_sha256', 'split_manifest_sha256'))):
            raise ValueError(f'Artifact provenance mismatch: {aid}')
        identity.update(artifact=aid, manifest_sha256=manifest.manifest_sha256)
        if method == 'harness':
            identity.update(judge_provider=manifest.options['judge_provider'], judge_model=manifest.options['judge_model'])
    return identity


def make_predictor(args, reg, identity):
    if args.method == 'lora':
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        from peft import PeftModel
        order = identity['labels']
        tok = AutoTokenizer.from_pretrained(str(ADAPTER))
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        tok.padding_side = 'right'
        device = args.device
        if device == 'auto':
            device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'
        print(f'Loading Qwen base {identity["base_revision"]} on {device}', flush=True)
        base = AutoModelForSequenceClassification.from_pretrained(BASE, revision=identity['base_revision'],
                    num_labels=len(order), id2label=dict(enumerate(order)), label2id={k:i for i,k in enumerate(order)})
        base.config.pad_token_id = tok.pad_token_id
        model = PeftModel.from_pretrained(base, str(ADAPTER), is_trainable=False).float().to(device).eval()
        def predict(t):
            vectors = []
            for pid in identity['probe_pool']:
                txt = t['answers'][pid].strip()
                if not txt:
                    continue
                enc = tok(txt, truncation=True, max_length=512, return_tensors='pt').to(device)
                with torch.inference_mode():
                    v = torch.softmax(model(**enc).logits.float(), dim=-1)[0].cpu().tolist()
                vectors.append(v)
            if not vectors:
                return {'candidate': None, 'score': None, 'status': 'abstention', 'model_scores': {}, 'nonblank_probes': 0}
            scores = {name: sum(v[i] for v in vectors)/len(vectors) for i, name in enumerate(order)}
            candidate = max(order, key=scores.get)
            return {'candidate': candidate, 'score': scores[candidate], 'status': 'candidate',
                    'model_scores': scores, 'nonblank_probes': len(vectors)}
        return predict
    from fingerprinting.schemas import ProbeIdentificationInput, Observation
    from fingerprinting.adapters.random_forest_panel import RandomForestPanelIdentifier
    from fingerprinting.adapters.harness import HarnessIdentifier
    manifest = reg.get(identity['artifact'])
    if args.method == 'random_forest':
        adapter = RandomForestPanelIdentifier(manifest)
    else:
        if not args.allow_live_judge or args.max_cases is None:
            raise ValueError('Harness requires --allow-live-judge and --max-cases')
        provider = identity['judge_provider']
        env = {'google': 'GEMINI_API_KEY', 'openai': 'OPENAI_API_KEY'}.get(provider)
        if not env or not os.environ.get(env):
            raise ValueError(f'Set the real judge credential privately: {env}')
        adapter = HarnessIdentifier(manifest, judge_provider=provider)
    probes = adapter.required_probes()
    if not {p.probe_id for p in probes} <= set(identity['probe_pool']):
        raise ValueError('Artifact requires probes absent from replay panel')
    def predict(t):
        obs = {p.probe_id: Observation(p.prompt_text, t['answers'][p.probe_id], prompt_id=p.probe_id,
                 completed_blank=not t['answers'][p.probe_id].strip()) for p in probes}
        r = adapter.identify(ProbeIdentificationInput(probes=obs))
        if r.outcome == 'error':
            raise ValueError('Classifier returned an error')
        scores = {k: float(v) for k,v in r.model_scores.items()}
        if args.method == 'random_forest':
            # Recover closed-set scores even when the artifact's old threshold rejects.
            if set(scores) != KNOWN:
                raise ValueError('RF must provide all ten class probabilities')
            candidate = max(scores, key=scores.get)
            return {'candidate': candidate, 'score': scores[candidate], 'status': 'candidate', 'model_scores': scores}
        explicit = r.diagnostics.get('unseen') is True
        candidate = r.candidate_model_id if r.diagnostics.get('legacy_status') in ('Identified', 'Verified') else None
        return {'candidate': candidate, 'score': r.score if candidate else None,
                'status': 'explicit_unseen' if explicit else 'candidate' if candidate else 'abstention',
                'model_scores': scores, 'judge_status': r.diagnostics.get('legacy_status')}
    return predict


def collect(args):
    reg, infos, traces = cases(args.partition)
    identity = identity_for(args, reg, infos, traces)
    path = WORK / f'{args.partition}_{args.method}.json'
    cache = read(path) if path.exists() else {'identity': identity, 'rows': {}}
    if cache['identity'] != identity:
        raise ValueError(f'Cache provenance changed: archive {path} before rerunning')
    selected = traces[:args.max_cases] if args.max_cases is not None else traces
    pending = [t for t in selected if t['case_id'] not in cache['rows']]
    if not pending:
        print(f'Already cached: {len(cache["rows"])} / {len(traces)}'); return
    predict = make_predictor(args, reg, identity)
    for t in pending:
        try:
            row = predict(t)
            score = row['score']
            if row['candidate'] is not None and (row['candidate'] not in KNOWN or score is None):
                raise ValueError('Invalid candidate')
            if score is not None and not (math.isfinite(score) and 0 <= score <= 1):
                raise ValueError('Invalid score')
        except Exception as exc:
            raise SystemExit(f'Inference stopped ({type(exc).__name__}: {exc}). Prior completed cases remain cached.') from exc
        row.update(truth=t['truth'], source_model=t['model_id'])
        cache['rows'][t['case_id']] = row
        write(path, cache)
        print(f'{args.method} {args.partition}: {len(cache["rows"])} / {len(traces)}', flush=True)


def load_predictions(partition):
    caches = {m: read(WORK / f'{partition}_{m}.json') for m in METHODS}
    identities = {m: c['identity'] for m,c in caches.items()}
    first = identities[METHODS[0]]
    for m,i in identities.items():
        for k in ('version','partition','datasets','probe_pool','prompt_set_version','case_ids'):
            if i[k] != first[k]:
                raise ValueError(f'Cache mismatch: {m} {k}')
        if set(caches[m]['rows']) != set(first['case_ids']):
            raise ValueError(f'Complete {partition}_{m}.json before sweeping/testing')
    rows = []
    for key in first['case_ids']:
        outputs = {m: caches[m]['rows'][key] for m in METHODS}
        truths = {(r['truth'], r['source_model']) for r in outputs.values()}
        if len(truths) != 1:
            raise ValueError('Ground truth mismatch')
        truth, source = truths.pop()
        if partition == 'calibration' and (truth not in KNOWN or source != truth):
            raise ValueError('Unseen identity leaked into calibration')
        rows.append((truth, source, outputs))
    return rows, identities


def qualifies(r, threshold):
    return r['status'] == 'candidate' and r['candidate'] is not None and r['score'] is not None and r['score'] >= threshold


def final_decision(outputs, order, thresholds):
    # Earlier methods can nominate but NEVER finalize. Last method owns rejection.
    last = order[-1]
    gate = outputs[last]
    if gate['status'] == 'explicit_unseen':
        return UNKNOWN
    if gate['status'] != 'candidate' or gate['score'] is None:
        return REVIEW
    if not qualifies(gate, thresholds[last]):
        return UNKNOWN
    for m in order[:-1]:
        if qualifies(outputs[m], thresholds[m]):
            return gate['candidate'] if outputs[m]['candidate'] == gate['candidate'] else REVIEW
    # No eligible earlier nomination: final verifier is the fallback.
    return gate['candidate']


def fallback_decision(outputs, order, thresholds):
    # Baseline: old first-passing method; no early unknown declaration.
    for m in order:
        if qualifies(outputs[m], thresholds[m]):
            return outputs[m]['candidate']
    last = outputs[order[-1]]
    if last['status'] == 'explicit_unseen' or (last['status'] == 'candidate' and last['score'] is not None):
        return UNKNOWN
    return REVIEW


def evaluate(rows, order, thresholds, policy, include_rows=False):
    decide = final_decision if policy == 'final_gate' else fallback_decision
    counts = Counter()
    unseen_by = {}
    details = []
    for truth, source, outputs in rows:
        pred = decide(outputs, order, thresholds)
        counts['n'] += 1
        counts['correct'] += pred == truth
        if truth == UNKNOWN:
            counts['unseen'] += 1
            counts['unseen_detected'] += pred == UNKNOWN
            counts['unseen_false_accept'] += pred in KNOWN
            counts['unseen_review'] += pred == REVIEW
            bucket = unseen_by.setdefault(source, Counter())
            bucket['n'] += 1
            bucket['detected'] += pred == UNKNOWN
            bucket['false_accept'] += pred in KNOWN
            bucket['review'] += pred == REVIEW
        else:
            counts['known'] += 1
            counts['known_correct'] += pred == truth
            counts['known_accepted'] += pred in KNOWN
            counts['known_false_reject'] += pred == UNKNOWN
            counts['known_review'] += pred == REVIEW
        if include_rows:
            details.append({'truth':truth, 'source_model':source, 'prediction':pred})
    def ratio(a,b): return counts[a]/counts[b] if counts[b] else None
    result = {'n':counts['n'], 'known_n':counts['known'], 'unseen_n':counts['unseen'],
              'known_accuracy':ratio('known_correct','known'), 'known_coverage':ratio('known_accepted','known'),
              'known_false_rejection_rate':ratio('known_false_reject','known'), 'known_review_rate':ratio('known_review','known'),
              'unknown_detection_rate':ratio('unseen_detected','unseen'), 'unseen_false_acceptance_rate':ratio('unseen_false_accept','unseen'),
              'unseen_review_rate':ratio('unseen_review','unseen'), 'open_set_accuracy':ratio('correct','n')}
    if include_rows:
        result.update(counts=dict(counts), per_unseen_model={m:dict(c) for m,c in unseen_by.items()}, rows=details)
    return result


def sweep(args):
    rows, identities = load_predictions('calibration')
    grid = [i/20 for i in range(21)]
    best_by_order = []
    for policy in ('final_gate','first_pass'):
        for order in itertools.permutations(METHODS):
            best, best_key = None, None
            for values in itertools.product(grid, repeat=3):
                ts = dict(zip(METHODS, values))
                m = evaluate(rows, order, ts, policy)
                if m['known_coverage'] < args.min_coverage:
                    continue
                # Known-only calibration: maximize correct known IDs, then prefer
                # stronger final rejection threshold without sacrificing accuracy/coverage.
                key = (m['known_accuracy'], m['known_coverage'], ts[order[-1]], -sum(ts.values()))
                if best_key is None or key > best_key:
                    best_key = key
                    best = {'policy':policy, 'order':list(order), 'thresholds':ts, 'calibration':m}
            if best is not None:
                best_by_order.append(best)
            print(f'{policy} {" -> ".join(order)}: {best["calibration"]["known_accuracy"] if best else "no feasible thresholds"}', flush=True)
    if not best_by_order:
        raise ValueError('No configurations meet known coverage requirement')
    # Select on known calibration ONLY. Prefer final-gate policy if performance ties.
    best_by_order.sort(key=lambda c:(c['calibration']['known_accuracy'], c['calibration']['known_coverage'], c['policy']=='final_gate', c['thresholds'][c['order'][-1]]), reverse=True)
    gate = next((c for c in best_by_order if c['policy']=='final_gate' and c['order'][-1] != 'lora'), None)
    if gate is None:
        raise ValueError('No feasible RF/Harness final-gate configuration; review coverage constraint')
    out = {'selected':gate, 'all_calibration_winners':best_by_order, 'min_known_coverage':args.min_coverage,
           'calibration_identities':identities, 'selection':'best known accuracy/coverage among RF or Harness final-gate configurations; no unseen cases used',
           'limitations':['Known-only calibration cannot optimize unknown recall directly.',
            'Six unseen identities are test-only in this experiment but prior results have already been inspected.',
            'LoRA notebook used prompt-held-out splitting; known persona replay may overlap LoRA training.',
            'LoRA mean-softmax aggregation and base revision are experimental; match both in integration.',
            'Raw classifier scores are not calibrated correctness probabilities; Harness score is judge fit.',
            'NEEDS_REVIEW is not UNKNOWN; errors are not unknown detections.',
            'Replay uses reconstructed traces, not independent live sessions.']}
    write(WORK / 'selected_thresholds.json', out)
    print(json.dumps(gate, indent=2))


def test():
    chosen = read(WORK / 'selected_thresholds.json')
    rows, ids = load_predictions('test')
    for m in METHODS:
        old, new = chosen['calibration_identities'][m], ids[m]
        ignore = {'partition','case_ids','datasets'}
        if {k:v for k,v in old.items() if k not in ignore} != {k:v for k,v in new.items() if k not in ignore}:
            raise ValueError(f'Artifact or inference configuration changed: {m}')
        if old['datasets'][KNOWN_DATA] != new['datasets'][KNOWN_DATA] or set(old['case_ids']) & set(new['case_ids']):
            raise ValueError('Calibration/test overlap or dataset changed')
    selected = chosen['selected']
    result = {'selected':selected, 'test_identities':ids, 'metrics':evaluate(rows, selected['order'], selected['thresholds'], selected['policy'], True),
              'exploratory_comparisons':[{'policy':c['policy'], 'order':c['order'], 'thresholds':c['thresholds'], 'metrics':evaluate(rows,c['order'],c['thresholds'],c['policy'])} for c in chosen['all_calibration_winners']],
              'limitations':chosen['limitations']}
    write(WORK / 'test_results.json', result)
    print(json.dumps({k:v for k,v in result['metrics'].items() if k != 'rows'}, indent=2))
    print(f'Saved {WORK / "test_results.json"}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    c = sub.add_parser('collect')
    c.add_argument('--method', choices=METHODS, required=True)
    c.add_argument('--partition', choices=('calibration','test'), default='calibration')
    c.add_argument('--max-cases', type=int)
    c.add_argument('--allow-live-judge', action='store_true')
    c.add_argument('--device', choices=('auto','cpu','mps','cuda'), default='auto')
    c.add_argument('--base-revision', default=DEFAULT_REVISION)
    c.add_argument('--rf-artifact', default='random_forest/v3')
    s = sub.add_parser('sweep')
    s.add_argument('--min-coverage', type=float, default=.9)
    sub.add_parser('test')
    args = p.parse_args()
    if not ROOT.is_dir(): p.error('Run from repository root')
    if args.command == 'collect':
        if args.max_cases is not None and args.max_cases < 1: p.error('--max-cases must be positive')
        collect(args)
    elif args.command == 'sweep':
        if not 0 <= args.min_coverage <= 1: p.error('--min-coverage must be 0–1')
        sweep(args)
    else:
        test()


if __name__ == '__main__':
    main()

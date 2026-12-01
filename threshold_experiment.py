"""Offline exploratory threshold experiment. Run from the repository root.
No registration, training, production config changes, or target API calls.
Harness uses a real, potentially billable judge only on explicit opt-in.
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
WORK = ROOT / '.local' / 'threshold_experiment'
ADAPTER = ROOT / '.local' / 'lora_v3_submission'
BASE = 'Qwen/Qwen2.5-1.5B'
REVISION = '8faed761d45a263340a0528343f099c05c9a4323'
DATASET = 'collector_raw/agentic-2026-11-26'
SPLIT = 'rf_panel_v1'
INITIAL = 'LM-05'
METHODS = ('harness', 'lora', 'random_forest')
EXPECTED = 16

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

def labels():
    mapping = read(ADAPTER / 'labels.json')
    if len(mapping) != EXPECTED or sorted(mapping.values()) != list(range(EXPECTED)) or 'gemini-3.1-pro' in mapping:
        raise ValueError('Expected the saved 16-class LoRA label mapping')
    return sorted(mapping, key=mapping.get)

def cases(partition):
    sys.path.insert(0, str(ROOT))
    from fingerprinting.onboarding import artifacts as a, datasets as d
    from fingerprinting.training.random_forest import load_traces
    reg = a.existing(ROOT)
    info = d.inspect_snapshot(ROOT, DATASET, SPLIT)
    if info['split_algorithm'] != d.PANEL_ALGORITHM:
        raise ValueError('Expected fixed-probe panel')
    for aid in ('harness/v2', 'random_forest/v2'):
        p = reg.get(aid).provenance
        if (p['training_dataset_id'] != DATASET or p['split_id'] != SPLIT or p['dataset_manifest_sha256'] != info['dataset_manifest_sha256'] or p['split_manifest_sha256'] != info['split_manifest_sha256']):
            raise ValueError(f'Provenance mismatch: {aid}')
    with tempfile.TemporaryDirectory() as td:
        export = Path(td) / 'cases.jsonl'
        d.export(ROOT, DATASET, SPLIT, partition, export)
        traces = load_traces(export, info['probe_pool'], info['prompt_set_version'])
    traces = [t for t in traces if t['model_id'] in labels()]
    if set(t['model_id'] for t in traces) != set(labels()):
        raise ValueError('Missing model coverage')
    # Deterministic round-robin, so a 3-case smoke test uses three models.
    groups = {k: [t for t in traces if t['model_id'] == k] for k in labels()}
    traces = [g[i] for i in range(max(map(len, groups.values()))) for g in groups.values() if i < len(g)]
    for t in traces:
        t['case_id'] = '|'.join([t['model_id'], t['persona_id'], str(t['sample_index'])])
    return reg, info, traces

def collect(args):
    reg, info, traces = cases(args.partition)
    method = args.method
    path = WORK / f'{args.partition}_{method}.json'
    artifact = {'lora':'local_lora_16_models', 'harness':'harness/v2', 'random_forest':'random_forest/v2'}[method]
    identity = {'artifact': artifact, 'partition':args.partition, 'dataset': DATASET, 'split':SPLIT,
                'split_sha256':info['split_manifest_sha256'], 'initial_prompt':INITIAL,
                'case_ids':[t['case_id'] for t in traces]}
    if method == 'lora':
        identity['weights_sha256'] = digest(ADAPTER / 'adapter_model.safetensors')
        identity['base_revision'] = REVISION
        identity['labels'] = labels()
    else:
        identity['manifest_sha256'] = reg.get(artifact).manifest_sha256
    cache = read(path) if path.exists() else {'identity':identity, 'rows':{}}
    if cache['identity'] != identity:
        raise ValueError(f'Cache provenance mismatch; preserve and rename {path} before a new run')
    if method == 'harness':
        if not args.allow_live_judge or args.max_cases is None:
            raise ValueError('Real judge requires --allow-live-judge and an explicit --max-cases budget')
        if not os.environ.get('GEMINI_API_KEY'):
            raise ValueError('Set GEMINI_API_KEY privately in your terminal; never commit it')
    if method == 'lora':
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        from peft import PeftModel
        order = labels()
        cfg = read(ADAPTER / 'adapter_config.json')
        if cfg.get('base_model_name_or_path') != BASE or cfg.get('task_type') != 'SEQ_CLS':
            raise ValueError('Unexpected adapter configuration')
        tok = AutoTokenizer.from_pretrained(str(ADAPTER))
        if tok.pad_token is None: tok.pad_token = tok.eos_token
        tok.padding_side = 'right'
        device = args.device
        if device == 'auto': device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'
        base = AutoModelForSequenceClassification.from_pretrained(BASE, revision=REVISION, num_labels=len(order), id2label=dict(enumerate(order)), label2id={k:i for i,k in enumerate(order)})
        base.config.pad_token_id = tok.pad_token_id
        model = PeftModel.from_pretrained(base, str(ADAPTER), is_trainable=False).float().to(device).eval()
        def predict(t):
            text = t['answers'][INITIAL].strip()
            if not text: return {'candidate':None, 'score':None, 'status':'blank_abstention'}
            enc = tok(text, truncation=True, max_length=512, return_tensors='pt').to(device)
            with torch.inference_mode():
                scores = torch.softmax(model(**enc).logits.float(), dim=-1)[0].cpu().tolist()
            i = max(range(len(scores)), key=scores.__getitem__)
            return {'candidate':order[i], 'score':scores[i], 'status':'candidate'}
    else:
        from fingerprinting.adapters.builders import real_adapter_constructors
        from fingerprinting.config import load_pipeline_config
        from fingerprinting.factory import PipelineFactory
        from fingerprinting.schemas import IdentificationInput, Observation
        config = ROOT / 'config' / 'experiments' / ('harness_v2.yaml' if method=='harness' else 'rf_panel_v2.yaml')
        strategy = PipelineFactory(reg, real_adapter_constructors()).build_stage2(load_pipeline_config(config, reg))
        adapter = strategy.identifiers[0]
        if method=='harness' and adapter.provider == 'mock': raise ValueError('Mock judge cannot calibrate thresholds')
        probes = adapter.required_probes()
        def predict(t):
            obs = {p.probe_id:Observation(p.prompt_text, t['answers'][p.probe_id], prompt_id=p.probe_id, completed_blank=not t['answers'][p.probe_id].strip()) for p in probes}
            result = adapter.identify(IdentificationInput(initial=obs[INITIAL], probes=obs))
            candidate = result.candidate_model_id
            if method == 'harness' and result.diagnostics.get('legacy_status') not in ('Identified','Verified'):
                candidate = None
            return {'candidate':candidate, 'score':result.score, 'status':result.outcome}
    # --max-cases limits total selected cases, including cached cases; reruns resume.
    chosen = traces[:args.max_cases] if args.max_cases is not None else traces
    for i,t in enumerate(chosen,1):
        key = t['case_id']
        if key in cache['rows']: continue
        try:
            row = predict(t)
            if row['score'] is not None and not (math.isfinite(row['score']) and 0 <= row['score'] <= 1): raise ValueError('Invalid score')
        except Exception as exc:
            print(f'Inference failed on case {i}: {type(exc).__name__}: {exc}', file=sys.stderr)
            raise SystemExit('Stopped. Completed predictions are cached; correct the error and rerun.')
        row['actual'] = t['model_id']
        cache['rows'][key] = row
        write(path, cache)
        print(f'{method}: {i}/{len(chosen)} complete', flush=True)
    print(f'Cache: {path} ({len(cache["rows"])} / {len(traces)} cases)')

def load_predictions(partition):
    caches = {m:read(WORK/f'{partition}_{m}.json') for m in METHODS}
    identities = [c['identity'] for c in caches.values()]
    for k in ('partition','dataset','split','split_sha256','initial_prompt','case_ids'):
        if any(i[k] != identities[0][k] for i in identities): raise ValueError(f'Incompatible caches: {k}')
    keys = identities[0]['case_ids']
    if any(set(c['rows']) != set(keys) for c in caches.values()): raise ValueError('Complete all three prediction caches before sweeping')
    result=[]
    for key in keys:
        row = {m:c['rows'][key] for m,c in caches.items()}
        actuals = {r['actual'] for r in row.values()}
        if len(actuals)!=1: raise ValueError('Mismatched ground truth')
        result.append((actuals.pop(),row))
    return result, {m:c['identity'] for m,c in caches.items()}

def simulate(rows, order, thresholds):
    count=Counter(); correct=Counter(); predicted=Counter(); actual=Counter(); calls=Counter()
    for truth, outputs in rows:
        actual[truth]+=1
        for method in order:
            calls[method]+=1
            r=outputs[method]
            if r['candidate'] is None or r['score'] is None or r['score'] < thresholds[method]: continue
            count[method]+=1; predicted[r['candidate']]+=1
            if r['candidate']==truth: correct[truth]+=1
            break
    n=len(rows); accepted=sum(count.values()); right=sum(correct.values())
    f1=sum(2*correct[k]/(actual[k]+predicted[k]) for k in actual)/len(actual)
    return {'n':n,'correct':right,'accepted':accepted,'rejected':n-accepted,'incorrect_accepted':accepted-right,
            'accuracy_all':right/n,'accuracy_accepted':right/accepted if accepted else None,'coverage':accepted/n,
            'macro_f1':f1,'accepted_by':dict(count),'calls_by':dict(calls)}

def sweep(args):
    rows,ids=load_predictions('calibration')
    order=args.order.split(',')
    if sorted(order)!=sorted(METHODS): raise ValueError('Order must include each method exactly once')
    # Include >1 to disable a stage; RF threshold zero is forced fallback when a candidate exists.
    grid = [i / 20 for i in range(21)]

    # Minimum allowed confidence for each classifier
    minimums = {
        'random_forest': args.min_rf,
        'harness': args.min_harness,
        'lora': args.min_lora
    }

    # Create a separate threshold grid for each classifier
    grids = []

    for method in METHODS:
        method_grid = []

        for threshold in grid:
            if threshold >= minimums[method]:
                method_grid.append(threshold)

        grids.append(method_grid)

    configs = []

    for values in itertools.product(*grids):
        ts=dict(zip(METHODS,values)); metrics=simulate(rows,order,ts)
        if metrics['coverage'] >= args.min_coverage:
            configs.append({'thresholds':ts,**metrics})
    if not configs: raise ValueError('No configurations meet minimum coverage')
    # Unresolved predictions count as failures in all-case accuracy and macro-F1.
    # Tie-break by coverage, then fewer classifier invocations, then stable grid order.
    configs.sort(key=lambda r:(r['accuracy_all'],r['macro_f1'],r['coverage'],-sum(r['calls_by'].values())),reverse=True)
    best=configs[0]
    out={'order':order,'min_coverage':args.min_coverage,'objective':'all-case accuracy, then macro-F1, coverage, fewer method calls','calibration_identities':ids,'best':best,'top_20':configs[:20],
         'standalone':{m:simulate(rows,[m],{m:0}) for m in METHODS},
         'limitations':['Closed-set 16-model fixed-panel exploratory calibration only.','One calibration persona; small sample.','No unknown-model false-acceptance assessment.','LoRA base revision reconstructed from repository history, not saved at training.','RF historical test previously evaluated; not a fresh independent test.','LoRA initial LM-05 was prompt-held-out, but full cross-method data independence is not certified.','Replay method calls are not measured live latency or cost.']}
    write(WORK/'selected_thresholds.json',out)
    print(json.dumps(out['best'],indent=2)); print(f'Saved {WORK / "selected_thresholds.json"}')

def test():
    selected=read(WORK/'selected_thresholds.json'); rows,ids=load_predictions('test')
    for m in METHODS:
        old=selected['calibration_identities'][m]; new=ids[m]
        for k,v in old.items():
            if k not in ('partition','case_ids') and new.get(k)!=v: raise ValueError(f'Artifact changed: {m} {k}')
        if set(old['case_ids'])&set(new['case_ids']): raise ValueError('Calibration/test trace overlap')
    metrics=simulate(rows,selected['order'],selected['best']['thresholds'])
    write(WORK/'test_results.json',{'order':selected['order'],'thresholds':selected['best']['thresholds'],'metrics':metrics,'limitations':selected['limitations']})
    print(json.dumps(metrics,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('collect');c.add_argument('--method',choices=METHODS,required=True);c.add_argument('--partition',choices=('calibration','test'),default='calibration');c.add_argument('--max-cases',type=int);c.add_argument('--allow-live-judge',action='store_true');c.add_argument('--device',choices=('auto','cpu','mps','cuda'),default='auto')
    s = sub.add_parser('sweep')

    s.add_argument('--order', default=','.join(METHODS))
    s.add_argument('--min-coverage', type=float, default=0.9)

    s.add_argument('--min-rf', type=float, default=0.0)
    s.add_argument('--min-harness', type=float, default=0.0)
    s.add_argument('--min-lora', type=float, default=0.0)

    sub.add_parser('test')
    args = p.parse_args()

    if not ROOT.is_dir(): p.error('Run from the repository root')
    if args.command=='collect':
        if args.max_cases is not None and args.max_cases<1:p.error('--max-cases must be positive')
        collect(args)
    elif args.command == 'sweep':
        if not 0 <= args.min_coverage <= 1:
            p.error('Coverage must be 0–1')

        for threshold in [args.min_rf, args.min_harness, args.min_lora]:
            if not 0 <= threshold <= 1:
                p.error('Minimum thresholds must be between 0 and 1')

        sweep(args)
    else:test()
if __name__=='__main__':main()

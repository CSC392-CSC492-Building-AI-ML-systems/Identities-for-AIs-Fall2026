"""Replay known and wholly held-out model identities with a pooled unseen outcome.

RF is offline. Harness defaults to mock plumbing (no accuracy). Actual judge
requires explicit consent AND a case budget; no target calls or retraining.
"""
from __future__ import annotations
import argparse
import json
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fingerprinting.onboarding import artifacts as a, datasets as d
from fingerprinting.training.random_forest import load_traces, metrics
from fingerprinting.adapters.random_forest_panel import RandomForestPanelIdentifier
from fingerprinting.adapters.harness import HarnessIdentifier
from fingerprinting.schemas import Observation, ProbeIdentificationInput


def summarize(rows):
    known=[r for r in rows if r['truth']!='unseen']; unseen=[r for r in rows if r['truth']=='unseen']
    return {'cases':len(rows),'correct':sum(r['truth']==r['prediction'] for r in rows),
            'known_cases':len(known),'known_correct':sum(r['truth']==r['prediction'] for r in known),
            'known_closed_set_correct':sum(r['truth']==r.get('closed_set_candidate') for r in known),
            'known_false_rejections':sum(r['prediction']=='unseen' for r in known),
            'unseen_cases':len(unseen),'unseen_correct':sum(r['prediction']=='unseen' for r in unseen),
            'unseen_false_matches':sum(r['prediction'] not in ('unseen','__no_prediction__') for r in unseen),
            'no_prediction':sum(r['prediction']=='__no_prediction__' for r in rows),
            'errors':sum(r.get('error',False) for r in rows)}


def evaluate(root, artifact_id, unseen_dataset, unseen_split, *, allow_live_judge=False,max_cases=None,all_unseen_personas=False):
    reg=a.existing(root); manifest=reg.get(artifact_id); p=manifest.provenance
    if not reg.readiness(artifact_id).ready: raise ValueError('Artifact not ready')
    known_dataset,known_split=p['training_dataset_id'],p['split_id']
    ki=d.inspect_snapshot(root,known_dataset,known_split); ui=d.inspect_snapshot(root,unseen_dataset,unseen_split)
    if ki['dataset_manifest_sha256']!=p['dataset_manifest_sha256'] or ki['split_manifest_sha256']!=p['split_manifest_sha256']: raise ValueError('Training provenance mismatch')
    if ui.get('usage')!='evaluation_only': raise ValueError('Unseen snapshot must be evaluation-only')
    known=set(manifest.supported_models); hidden=set(ui['partitions']['test']['models'])
    if not hidden or known & hidden or set(ki['partitions']['test']['models'])!=known: raise ValueError('Invalid known/unseen model partition')
    if ki['probe_pool']!=ui['probe_pool'] or ki['prompt_set_version']!=ui['prompt_set_version'] or ki['persona_partitions']['test']!=ui['persona_partitions']['test']: raise ValueError('Incompatible panels or test personas')
    if not manifest.options.get('unseen_policy'): raise ValueError('Artifact lacks unseen policy')
    if max_cases is not None and (type(max_cases) is not int or not 1<=max_cases<=500): raise ValueError('Case budget must be 1–500')
    if allow_live_judge and (manifest.adapter!='harness' or max_cases is None): raise ValueError('Live judge requires Harness and explicit max-cases')
    identifier=RandomForestPanelIdentifier(manifest) if manifest.adapter=='random_forest' else HarnessIdentifier(manifest,judge_provider=manifest.options['judge_provider'] if allow_live_judge else 'mock') if manifest.adapter=='harness' else None
    if identifier is None: raise ValueError('Only RF and Harness supported')
    mock=manifest.adapter=='harness' and not allow_live_judge
    probes=identifier.required_probes()
    with tempfile.TemporaryDirectory() as tmp:
        def load(dataset,split,part):
            path=Path(tmp)/(dataset.rsplit('/',1)[-1]+'_'+part+'.jsonl'); d.export(root,dataset,split,part,path)
            return load_traces(path,ki['probe_pool'],ki['prompt_set_version'])
        primary=[('known_test',t) for t in load(known_dataset,known_split,'test')]+[('unseen_test',t) for t in load(unseen_dataset,unseen_split,'test')]
        # Round robin model identities for bounded smoke tests, never use labels as features.
        if max_cases is not None:
            by={m:[pair for pair in primary if pair[1]['model_id']==m] for m in sorted(known|hidden)}
            primary=[rs[i] for i in range(max(map(len,by.values()))) for rs in by.values() if i<len(rs)]
        pairs=primary[:max_cases] if max_cases is not None else primary
        if all_unseen_personas:
            if max_cases is not None: raise ValueError('All unseen personas requires full offline run without a case limit')
            if manifest.adapter!='random_forest': raise ValueError('All-persona auxiliary report is RF-only')
            pairs+= [('unseen_other_personas',t) for part in ('train','calibration','validation') for t in load(unseen_dataset,unseen_split,part)]
        rows=[]
        for cohort,t in pairs:
            row={'cohort':cohort,'source_model':t['model_id'],'persona_id':t['persona_id'],'sample_index':t['sample_index'],'truth':t['model_id'] if cohort=='known_test' else 'unseen'}
            try:
                ctx=ProbeIdentificationInput(probes={q.probe_id:Observation(q.prompt_text,t['answers'][q.probe_id],prompt_id=q.probe_id,completed_blank=not t['answers'][q.probe_id].strip()) for q in probes})
                r=identifier.identify(ctx)
                pred='unseen' if r.diagnostics.get('unseen') is True else r.candidate_model_id or '__no_prediction__'
                if pred not in known|{'unseen','__no_prediction__'}: raise ValueError('Invalid candidate')
                row.update(prediction='__no_prediction__' if mock else pred,top_known_score=r.score if not mock else None,closed_set_candidate=max(r.model_scores,key=r.model_scores.get) if r.model_scores else None,error=r.outcome=='error')
            except Exception:
                row.update(prediction='__no_prediction__',top_known_score=None,closed_set_candidate=None,error=True)
            rows.append(row)
    primary_rows=[r for r in rows if r['cohort']!='unseen_other_personas']
    result={'schema':'open_set_evaluation_v1','artifact_id':artifact_id,'artifact_manifest_sha256':manifest.manifest_sha256,
            'dataset_id':known_dataset,'split_id':known_split,'dataset_manifest_sha256':ki['dataset_manifest_sha256'],'split_manifest_sha256':ki['split_manifest_sha256'],
            'unseen_dataset_id':unseen_dataset,'unseen_split_id':unseen_split,'unseen_dataset_manifest_sha256':ui['dataset_manifest_sha256'],'unseen_split_manifest_sha256':ui['split_manifest_sha256'],
            'selected_panel':[q.probe_id for q in probes],'independent_holdout_certified':False,'unknown_family_evaluated':False,'target_api_calls':0,
            'status':'mock_plumbing_only' if mock else 'exploratory_open_set_replay','case_limit':max_cases,'available_primary_cases':len(primary),
            'note':'Reconstructed stateless fixed-probe traces. Test personas held out; unseen identities excluded from training, selection, calibration and reference profiles. Not an independent certified holdout. No predictions count as errors/abstentions, never unseen. RF rejection score is not calibrated correctness probability.'}
    if manifest.adapter=='harness': result.update(judge_provider=identifier.provider,judge_calls_attempted=len(rows) if allow_live_judge else 0)
    if mock:
        result.update(cases=len(rows),errors=sum(r['error'] for r in rows));return result
    labels=sorted(known)+['unseen']+(['__no_prediction__'] if any(r['prediction']=='__no_prediction__' for r in primary_rows) else [])
    result.update(test_metrics=metrics([r['truth'] for r in primary_rows],[r['prediction'] for r in primary_rows],labels),primary=summarize(primary_rows),
                  known_only=summarize([r for r in rows if r['truth']!='unseen']),all_unseen_personas=summarize([r for r in rows if r['truth']=='unseen']),
                  per_unseen_source_model={m:summarize([r for r in rows if r['source_model']==m]) for m in sorted(hidden)},rows=rows)
    if manifest.adapter=='random_forest': result['unseen_threshold']=identifier.unseen_threshold
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact',default='random_forest/v3');parser.add_argument('--unseen-dataset',default='collector_raw/retrain-2026-12-01-unseen');parser.add_argument('--unseen-split',default='six_probe_persona_v1')
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--max-cases',type=int);parser.add_argument('--all-unseen-personas',action='store_true');parser.add_argument('--allow-live-judge',action='store_true',help='Consent to send probe/reference text to the configured judge; potentially billable')
    args=parser.parse_args()
    if args.output.exists():parser.error('Output already exists')
    result=evaluate(ROOT,args.artifact,args.unseen_dataset,args.unseen_split,allow_live_judge=args.allow_live_judge,max_cases=args.max_cases,all_unseen_personas=args.all_unseen_personas)
    a.write_new(args.output,a.json_text(result));print(json.dumps({k:v for k,v in result.items() if k not in ('rows','test_metrics')},indent=2))
    return 0
if __name__=='__main__':sys.exit(main())

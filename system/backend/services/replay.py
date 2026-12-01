"""Local, credential-free fixed-panel demonstration, not a live session or accuracy test."""
from __future__ import annotations
import json
import tempfile
from pathlib import Path
from uuid import uuid4

import yaml
from ...fingerprinting.onboarding import datasets as d
from ...fingerprinting.training.random_forest import load_traces
from ...fingerprinting.schemas import Observation
from ...fingerprinting.strategies import ReplayTargetClient
from ..ui_results import summarize_stage2_result
from .stage2 import ROOT, make_stage2_gateway

DATASET = 'collector_raw/agentic-2026-11-26'
SPLIT = 'rf_panel_v1'
INITIAL = 'CPU-only demonstration prompt'


def load_demo_traces(root=ROOT):
    """Verify the existing snapshot/split, then reuse the RF trace loader.

    No ground truth or model/persona metadata is passed to inference.
    All eligible groups are available, including blanks; errors are excluded by
    the existing split protocol. No incomplete or mixed traces are fabricated.
    """
    root = Path(root)
    base, _, _, directory, groups = d.load_verified_split(root, DATASET, SPLIT)
    meta = json.loads((directory/'split_manifest.json').read_text(encoding='utf-8'))
    partitions = {p: name for name, ps in meta['persona_partitions'].items() for p in ps}
    members = {r['record_id'] for name in d.PARTITIONS for r in groups[name]}
    with tempfile.TemporaryDirectory() as tmp:
        export = Path(tmp)/'panel.jsonl'
        with export.open('wb') as out:
            seen = set()
            for _, path in d.raw_files(base/'raw'):
                for _, row, line in d.read_rows(path):
                    rid = row['record_id']
                    if rid in members:
                        if rid in seen:
                            raise ValueError('Duplicate replay record')
                        seen.add(rid)
                        out.write(line if line.endswith(b'\n') else line+b'\n')
            if seen != members:
                raise ValueError('Replay membership mismatch')
        traces = load_traces(export, meta['probe_pool'], meta['prompt_set_version'])
    return [{**t, 'partition': partitions[t['persona_id']]} for t in traces]


def analyze_demo(trace, *, root=ROOT, expected_model_id=None):
    """Execute the actual review profile with recorded evidence and an abstaining judge."""
    root = Path(root)
    gateway = make_stage2_gateway(root/'config/experiments/live_stage2_review.yaml', system_root=root,
                                  live_judge=False)
    if [m.name for m in gateway.workflow.pipeline.stage2.identifiers] != ['harness','random_forest']:
        raise ValueError('Offline demo requires the Harness/RF profile; synthetic initial reply cannot evaluate LoRA')
    # The recorded rows do not store prompt text. Verify the bound query text
    # against the pinned collection definition, as the release evaluator does.
    defs = {p['id']: p['text'] for p in yaml.safe_load((root/'models/harness/v2/collector/prompts/fingerprinting_prompts.yaml').read_text(encoding='utf-8'))['prompts']}
    probes = {p.probe_id:p for m in gateway.workflow.pipeline.stage2.identifiers for p in m.required_probes()}
    if set(probes) != set(trace['answers']) or any(defs.get(k) != p.prompt_text for k,p in probes.items()):
        raise ValueError('Recorded panel and configured probes differ')
    observations = {k:Observation(p.prompt_text, trace['answers'][k], k,
                        completed_blank=not trace['answers'][k].strip()) for k,p in probes.items()}
    observations['UI-INITIAL'] = Observation(INITIAL, 'This initial reply is synthetic.', 'UI-INITIAL')
    target = ReplayTargetClient(observations)
    report = gateway.workflow.analyze(INITIAL, target, request_id=str(uuid4()), use_stage1=False)
    view = summarize_stage2_result(report, None, gateway.workflow.catalog, gateway.judge)
    if expected_model_id is not None:
        from ..chat_results import build_chat_turn, safe_card
        from ..cards_repository import RepositoryCards
        repository=RepositoryCards(root.parent)
        if not gateway.workflow.catalog.has(expected_model_id): raise ValueError('Unknown expected model')
        view['chat_turn']=build_chat_turn(report,view,INITIAL,{'expected_model_id':expected_model_id,'expected_card':safe_card(repository,expected_model_id),'expected_source':'user_expectation'},gateway.workflow.catalog,repository)
    return {'mode':'offline_replay','dataset_id':DATASET,'split_id':SPLIT,
            'fixture_model_id':trace['model_id'],'persona_id':trace['persona_id'],
            'sample_index':trace['sample_index'],'partition':trace['partition'],
            'blank_probe_ids':[k for k,v in trace['answers'].items() if not v.strip()],
            'initial_reply':'synthetic','target_api_calls':0,'replay_queries':len(target.asked),
            'target_queries':report.target_queries,'ui_result':view,
            'status':'error' if report.fingerprint.final.status == 'error' else 'needs_review'}

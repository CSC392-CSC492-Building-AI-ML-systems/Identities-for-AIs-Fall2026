"""Inspect v311 bundle, optionally smoke-test and bind a cached base commit.

No target requests, automatic model downloads or training. --bind is explicit
local operator approval, not scientific validation or a release certificate.
Stop services before binding; binding is one-time and pins the manifest hash.
"""
from __future__ import annotations
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from system.fingerprinting.onboarding import artifacts as a
from system.fingerprinting.adapters.lora_panel import LoRAProbeIdentifier, verify_bundle
from system.fingerprinting.schemas import Observation, ProbeIdentificationInput
ROOT=Path(__file__).resolve().parents[1]


def check(root, revision=None, *, bind=False, smoke=False):
    reg=a.existing(Path(root)); m=reg.get('lora/v311'); head=verify_bundle(m)
    ident=LoRAProbeIdentifier(m)
    result={'artifact_id':m.artifact_id,'bundle_integrity':True,'head':head,'labels':list(ident.labels),
            'probe_ids':[q.probe_id for q in ident.required_probes()],'base_revision':m.options.get('base_model_revision'),
            'training_revision_confirmed':False,'inference_tested':False,
            'bound':bool(re.fullmatch('[0-9a-f]{40}',str(m.options.get('base_model_revision') or ''))),
            'external_api_calls':0}
    if bind or smoke or revision is not None:
        rev=revision or m.options.get('base_model_revision')
        if not re.fullmatch('[0-9a-fA-F]{40}',str(rev or '')):raise ValueError('Supply an exact 40-character cached base-model commit')
        rev=rev.lower()
        if m.options.get('base_model_revision') not in (None,rev):raise ValueError('Already bound to another revision; do not overwrite this artifact')
        opt={**m.options,'base_model_revision':rev}
        ident=LoRAProbeIdentifier(replace(m,options=opt))
        ident.preflight()
        probes={q.probe_id:Observation(q.prompt_text,'Local compatibility test response.',q.probe_id) for q in ident.required_probes()}
        report=ident.identify(ProbeIdentificationInput(probes))
        result.update(base_revision=rev,inference_tested=True,smoke_score=report.score,smoke_score_type=report.score_type)
        if bind:
            if m.options.get('base_model_revision') is None:
                data=a.read_json(m.manifest_path); data['options']=opt
                data['provenance']['base_revision_status']='local_inference_commit_bound_training_revision_unconfirmed'
                data['provenance']['status']='local_smoke_passed_experimental_probe_adapter'
                with tempfile.NamedTemporaryFile('w',dir=m.directory,encoding='utf-8',delete=False) as f:
                    temp=Path(f.name);f.write(a.json_text(data))
                try:
                    if a.digest(m.manifest_path)!=m.manifest_sha256:raise ValueError('Manifest changed during review; rerun')
                    os.replace(temp,m.manifest_path)
                finally:temp.unlink(missing_ok=True)
            result['bound']=True
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-revision');p.add_argument('--smoke',action='store_true');p.add_argument('--bind',action='store_true')
    args=p.parse_args()
    try:print(json.dumps(check(ROOT,args.base_revision,bind=args.bind,smoke=args.smoke),indent=2));return 0
    except Exception as exc:
        # Local developer command only, no target credentials or prompts involved.
        print(f'LoRA preflight failed: {type(exc).__name__}: {exc}',file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())

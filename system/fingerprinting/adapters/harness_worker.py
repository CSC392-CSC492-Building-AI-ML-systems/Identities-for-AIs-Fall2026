"""Isolated legacy AI Harness worker.

Runs each Harness version in its own interpreter, so independent reference
snapshots and legacy absolute imports cannot contaminate other versions.
Accepts only a JSON object on stdin, prints one delimited JSON result on stdout.
"""
from __future__ import annotations

import json
import sys
import os
from pathlib import Path

MARKER = '__FINGERPRINTING_HARNESS_RESULT__='


def main() -> None:
    if len(sys.argv) != 2:
        raise ValueError('Usage: harness_worker.py <artifact-root>')
    root = Path(sys.argv[1]).resolve()
    agent = root / 'agent'
    cards = root / 'cards'
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    review_only = manifest.get('options', {}).get('reference_abi') == 'catalog_reference_v2'
    if not (agent / 'identify_api.py').is_file() or (not review_only and not (cards / 'cardlib.py').is_file()):
        raise FileNotFoundError('Harness artifact lacks agent/identify_api.py or cards/cardlib.py')
    sys.path.insert(0, str(agent))
    if not review_only:
        sys.path.insert(0, str(cards))
    from identify_api import identify
    import check_chatbot
    if os.environ.get('FINGERPRINTING_DEPLOYMENTS_DIR'):
        check_chatbot.DEPLOYMENTS = Path(os.environ['FINGERPRINTING_DEPLOYMENTS_DIR']).resolve()

    request = json.load(sys.stdin)
    if review_only and request['judge_provider'] != 'mock':
        # Override only the imported transport, leaving pinned reference and rule code intact.
        from judge_transport import call_judge
        check_chatbot.call_llm = call_judge
    diagnostic = {}
    if review_only and request['judge_provider'] != 'mock':
        from harness_diagnostics import rule_code
        original_rules=check_chatbot.apply_rules
        original_misfits=check_chatbot.code_misfits
        original_sibling=check_chatbot.sibling_check
        def rules(*args, **kwargs):
            result=original_rules(*args, **kwargs)
            diagnostic['rule']=rule_code(result[1])
            return result
        def misfits(*args, **kwargs):
            result=original_misfits(*args, **kwargs)
            diagnostic['misfits']=result
            return result
        def sibling(*args, **kwargs):
            result=original_sibling(*args, **kwargs)
            diagnostic['sibling_adjusted']=bool(result[1])
            return result
        check_chatbot.apply_rules=rules
        check_chatbot.code_misfits=misfits
        check_chatbot.sibling_check=sibling
    response = identify(
        answers=request['answers'],
        domain=request.get('domain'),
        deployment=None if review_only else request.get('deployment'),
        judge_provider=request['judge_provider'],
        judge_model=request['judge_model'],
        handoff_below=request['handoff_below'],
    )
    if review_only and request['judge_provider'] != 'mock':
        version=(response.get('judge') or {}).get('version')
        diagnostic['judge_candidate_model_id']=next((k for k,v in check_chatbot.MODELS.items() if v[1]==version),None)
        diagnostic['fit_score']=response.get('fit_score')
        diagnostic['legacy_handoff']=response.get('handoff_to_next_method')
        identified=response.get('identified') or {}
        diagnostic['identified_developer']=identified.get('developer')
        diagnostic['identified_line']=identified.get('family')
        response['public_harness']=diagnostic
    print(MARKER + json.dumps(response, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        from harness_diagnostics import ERRORS
        code=getattr(exc,'category',None)
        print('HARNESS_ERROR='+ (code if isinstance(code,str) and code in ERRORS else 'worker_failed'),file=sys.stderr)
        sys.exit(2)

"""Repeatable F7 match/mismatch demonstration; no credentials or external calls."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from system.backend.services.replay import analyze_demo, load_demo_traces


def run_demo():
    trace = next(t for t in load_demo_traces() if (t['model_id'], t['persona_id'], t['sample_index']) == ('claude-haiku-4.5','BK4',0))
    output = []
    for expected, relation in [('claude-haiku-4.5','no_mismatch_detected'), ('llama3.1-8b','potential_mismatch')]:
        result = analyze_demo(trace, expected_model_id=expected)
        turn = result['ui_result']['chat_turn']
        checks = {'expected_relation':turn['relation']==relation,
                  'expected_card':turn['expected']['card'] is not None,
                  'candidate_is_recorded_identity':any(c['model_id']==trace['model_id'] for c in turn['candidates']),
                  'candidate_not_confirmed':turn['identity_confirmed'] is False,
                  'no_external_calls':result['target_api_calls']==0,
                  'synthetic_reply_preserved':turn['reply']=='This initial reply is synthetic.',
                  'six_probes':len([p for p in result['target_queries'] if p!='UI-INITIAL'])==6}
        if relation=='potential_mismatch':
            checks['card_differences']=any(c['comparison']['status']=='compared' and bool(c['comparison']['changes']) for c in turn['candidates'])
        output.append({'scenario':relation,'expected':expected,'recorded_identity':trace['model_id'],
                       'observed_relation':turn['relation'],'checks':checks})
    return {'mode':'recorded replay with actual RF V2 and mock Harness; not a live accuracy experiment',
            'scenarios':output,'passed':all(all(x['checks'].values()) for x in output)}


if __name__=='__main__':
    result=run_demo()
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)

"""CPU-only replay demonstration using real RF and mock Harness; no external calls."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from system.backend.services.replay import load_demo_traces, analyze_demo


def main():
    trace=next(t for t in load_demo_traces() if t['model_id']=='claude-haiku-4.5' and t['persona_id']=='BK4' and t['sample_index']==0)
    result=analyze_demo(trace)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if any(x['method']=='random_forest' and x['status']=='candidate' for x in result['ui_result']['method_candidates']) else 1

if __name__=='__main__':
    raise SystemExit(main())

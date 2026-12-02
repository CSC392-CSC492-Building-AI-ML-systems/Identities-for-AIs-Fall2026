"""Sanitized Harness observability. Never return free-form judge text or probes."""
import math
import re

PROBES = {'LM-01','LM-05','LM-06','I1','I2','V1-15'}
RULES = {'unknown_developer','probe_mismatch','cutoff_mismatch','other_rule','none'}
ERRORS = {'judge_credentials','judge_http_400','judge_http_401','judge_http_403','judge_http_404','judge_http_429','judge_http_5xx','judge_http_other','judge_incomplete','judge_missing_text','judge_invalid_json','judge_timeout','judge_connection','judge_invalid_response','worker_timeout','worker_failed','method_error'}

def rule_code(rule):
    if not rule: return 'none'
    if rule.startswith('names ') and rule.endswith('which makes none of the known models'): return 'unknown_developer'
    if re.match(r'^\d+ probes do not fit ',rule): return 'probe_mismatch'
    if rule.startswith('states a different data cutoff date than '): return 'cutoff_mismatch'
    return 'other_rule'


def _allowed(value, names):
    return value if isinstance(value,str) and value in names else None


def sanitize(raw, supported, developers=frozenset(), lines=frozenset()):
    if not isinstance(raw,dict): return {}
    mid=raw.get('judge_candidate_model_id')
    fit=raw.get('fit_score')
    if not isinstance(fit,(int,float)) or isinstance(fit,bool) or not math.isfinite(fit) or not 0<=fit<=1: fit=None
    rows=[]
    for item in raw.get('misfits',[]) if isinstance(raw.get('misfits'),list) else []:
        if not isinstance(item,str): continue
        match=re.fullmatch(r'(LM-01|LM-05|LM-06|I1|I2|V1-15): ((?:date|length|blank|refusal)(?:/(?:date|length|blank|refusal))*)',item)
        if match: rows.append({'probe_id':match[1],'checks':match[2].split('/')})
    rule=raw.get('rule'); rule=rule if isinstance(rule,str) and rule in RULES else 'other_rule'
    return {'judge_candidate_model_id':mid if isinstance(mid,str) and mid in supported else None,
            'fit_score':fit,'misfits':rows,'rule':rule,
            'sibling_adjusted':raw.get('sibling_adjusted') is True,
            'legacy_handoff':raw.get('legacy_handoff') is True,
            # Only catalog developer/line names, never free text.
            'identified_developer':_allowed(raw.get('identified_developer'),developers),
            'identified_line':_allowed(raw.get('identified_line'),lines)}


def public_diagnostics(attempt, supported, developers=frozenset(), lines=frozenset()):
    if attempt.get('outcome')=='error':
        reason=attempt.get('reason','')
        # The exact locally constructed error marker only, never remote text.
        match=re.fullmatch(r'HarnessExecutionError: Harness diagnostic: ([a-z0-9_]+)',reason) if isinstance(reason,str) else None
        return {'error_category':match[1] if match and match[1] in ERRORS else 'method_error'}
    raw=(attempt.get('diagnostics') or {}).get('public_harness')
    return sanitize(raw,supported,developers,lines) if raw is not None else {}

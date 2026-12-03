"""Review-only first-pass policy adapted from team threshold_open_set.py.
Raw scores are method-specific, not calibrated probabilities of correctness.
"""
import math
from dataclasses import replace

ORDER = ('random_forest','harness','lora')
THRESHOLDS = (0.45,0.85,0.65)
NAME = 'sequential_threshold'


def evidence(result, known):
    if result.outcome == 'error':
        return None, None, 'error'
    if result.method == 'harness':
        if result.diagnostics.get('mock_judge') or result.diagnostics.get('judge_provider') == 'mock':
            return None, None, 'abstention'
        if result.diagnostics.get('unseen') is True:
            return None, None, 'explicit_unseen'
        candidate = result.candidate_model_id if result.diagnostics.get('legacy_status') in ('Identified','Verified') else None
        score = result.score
    else:
        scores = result.model_scores
        if not scores:
            return None, None, 'abstention'
        if set(scores) != set(known) or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in scores.values()) or abs(sum(scores.values())-1)>1e-3:
            return None, None, 'error'
        candidate = max(scores,key=scores.get)
        score = scores[candidate]
    if candidate not in known or type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
        return None,None,'abstention'
    return candidate, float(score), 'candidate'


def apply(result, known, threshold, final):
    candidate, score, status = evidence(result, known)
    qualifies = status == 'candidate' and score >= threshold
    decision = ('selected' if qualifies else 'unseen' if final and status in ('candidate','explicit_unseen')
                else 'needs_review' if final else 'handoff')
    # Keep all candidates review-only. The pipeline's accepted_model_id remains None.
    diag = {**result.diagnostics, 'sequence_decision':decision, 'sequence_threshold':threshold,
            'sequence_evidence_status':status, 'sequence_candidate':candidate, 'sequence_score':score,
            'unseen':decision=='unseen'}
    return replace(result, outcome='error' if result.outcome=='error' or status=='error' else 'unknown',
                   accepted_model_id=None, candidate_model_id=candidate if qualifies else None,
                   score=score if score is not None else result.score, handoff_requested=True,
                   diagnostics=diag, reason=result.reason if result.outcome=='error' else 'First-pass '+decision+'; review only')

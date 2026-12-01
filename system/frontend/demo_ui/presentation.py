"""Pure presentation helpers; no classifier decisions, I/O or credential access."""

RELATIONS = {
    'unseen': ('warning', 'Potential unseen model', 'No individual identity suggested. Experimental rejection, not a confirmed change.'),
    'no_mismatch_detected': ('info', 'No mismatch detected', 'Available candidate evidence matches the expectation. Continuity is not verified.'),
    'potential_mismatch': ('warning', 'Potential model change', 'The current candidate differs from the expected model. Review documented differences.'),
    'disagreement': ('warning', 'Methods disagree', 'The available identification evidence is inconsistent. No identity or change is confirmed.'),
    'insufficient_evidence': ('info', 'Insufficient evidence', 'No usable candidate. The expected card is for reference only.'),
}

JOB_ERRORS = {
    'PROFILE_UNAVAILABLE': 'The selected classifier profile could not be loaded. Run the local check_live_profiles.py diagnostic, verify Registry and restart the worker.',
    'PROFILE_WORKER_UNSUPPORTED': 'The worker does not support per-job classifier profiles. Stop old workers and restart the updated Stage 2 worker.',
    'PROFILE_CHANGED': 'The classifier configuration or manifest changed since submission. Verify the intended artifact in Registry before submitting a new job.',
    'JUDGE_OPERATOR_DISABLED': 'External judge consent was given, but the worker was not started with --allow-live-judge. Enable the judge or select RF-only (or combined without judge consent).',
    'JUDGE_CREDENTIAL_MISSING': 'The worker is missing the configured external judge credential. Set it in the worker terminal and restart, or disable judge consent where supported.',
    'JUDGE_NOT_CONFIGURED': 'The external judge is unavailable. Check worker configuration and credentials, or choose an RF-only profile.',
    'PROVIDER_ERROR': 'The target provider could not complete the request. Check routing, credentials, quota and the worker terminal.',
    'CREDENTIAL_UNAVAILABLE': 'Temporary target credentials are unavailable. Check the API/worker configuration.',
    'ANALYSIS_FAILED': 'Fingerprinting could not finish. Check the worker terminal; any delivered original answer remains available.',
    'JOB_EXPIRED': 'The job expired before processing. Check that the Stage 2 worker is running.',
    'WORKER_INTERRUPTED': 'The worker stopped during processing. Check worker status before starting another request.',
}


def relation_message(turn, *, pending=False, analysis_failed=False):
    if analysis_failed:
        return ('warning', 'Analysis incomplete', 'The original reply is retained; expected documentation is reference only.')
    if pending:
        return ('info', 'Checking model identity', 'Your answer is ready. Fingerprinting continues independently.')
    return RELATIONS.get(turn.get('relation'), RELATIONS['insufficient_evidence'])


def job_error_message(code):
    return JOB_ERRORS.get(code, 'The job could not finish. Check the local API and worker terminals.') + ' No automatic resubmission.'


def card_summary(card):
    if not card:
        return 'Card unavailable'
    domains = card.get('domains') or []
    fields = [f for d in domains for f in d.get('fields', [])]
    documented = sum(not f.get('missing', False) and f.get('value') is not None for f in fields)
    return f'{len(domains)} documented domain(s) · {documented}/{len(fields)} fields with values' if domains else 'No documented domains'


def difference_groups(comparison):
    groups = {}
    for field in comparison.get('changes', []):
        groups.setdefault(field['domain'], []).append(field)
    return sorted(groups.items())

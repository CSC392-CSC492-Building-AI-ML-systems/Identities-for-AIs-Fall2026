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
    'JUDGE_OPERATOR_DISABLED': 'External judge consent was given, but the worker was not started with --allow-live-judge. Enable the judge for sequential chat. Standalone RF or LoRA can be tested through the API.',
    'JUDGE_CREDENTIAL_MISSING': 'The worker is missing the configured external judge credential. Set it in the worker terminal and restart, or disable judge consent where supported.',
    'LORA_BASE_UNBOUND': 'Bind the cached Qwen base revision with check_lora_v311.py before enabling LoRA or the sequential profile.',
    'LORA_INFERENCE_UNAVAILABLE': 'Local LoRA inference failed its preflight. Run check_lora_v311.py --smoke and verify dependencies and memory.',
    'LORA_OPERATOR_DISABLED': 'LoRA is disabled. Complete local setup, set SYSTEM_ENABLE_EXPERIMENTAL_LORA=1 in the API, worker and frontend terminals, and restart all three services.',
    'JUDGE_NOT_CONFIGURED': 'The external judge is unavailable. Check worker configuration and credentials, For standalone RF testing, use the API.',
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


PROVIDER_HINTS = {
    'provider_credentials_rejected': 'The provider rejected the target credentials. Check the provider API key and model permissions in Settings.',
    'provider_rate_limited': 'The provider rate limit or quota was reached. Check your quota or wait before manually trying again.',
    'provider_invalid_request': 'The provider rejected the request. Verify the routing ID, model availability and request configuration.',
    'provider_timeout': 'The target timed out. Check the provider connection and use a shorter prompt or a faster model.',
    'provider_connection_failed': 'The target connection failed. Check network access and whether the provider or local Ollama service is running.',
    'provider_incomplete_response': 'The target did not return completed text. It may have exceeded the generation limit or stopped early; try a shorter prompt or check the provider completion reason.',
    'provider_empty_response': 'The target returned no usable response. Try another prompt and check provider status.',
    'provider_failed': 'The provider could not complete the request. Check the worker terminal and provider status.',
}

METHOD_NAMES = {'random_forest':'Random Forest V3', 'harness':'Agentic Harness V3', 'lora':'LoRA V3.11'}
STATUS_ICONS = {'no_mismatch_detected':'✓', 'potential_mismatch':'⚠', 'unseen':'?', 'disagreement':'⚠', 'insufficient_evidence':'○'}


def progress_message(job):
    if job.get('status') == 'queued':
        return 'Waiting for the identification worker…'
    method = METHOD_NAMES.get(job.get('progress_method'))
    if method:
        phase = job.get('progress_phase')
        return f'{method} — ' + ('Collecting required probes…' if phase == 'collecting' else 'Analyzing fingerprinting evidence…')
    if job.get('partial_chat_turn'):
        return 'Checking model identity…'
    return 'Preparing the selected profile or waiting for the target answer…'


def needs_transcript_refresh(before, after):
    """Only the first answer and terminal transition require rebuilding chat."""
    return (after.get('status') in ('completed','failed') and before.get('status') != after.get('status')
            or not before.get('partial_chat_turn') and bool(after.get('partial_chat_turn')))


def status_icon(turn, *, pending=False, analysis_failed=False):
    return '⚠' if analysis_failed else '◷' if pending else STATUS_ICONS.get(turn.get('relation'),'○')


def job_error_message(code, category=None, completion=None):
    if code == 'PROVIDER_ERROR' and category in PROVIDER_HINTS:
        if category == 'provider_incomplete_response' and completion in ('MAX_TOKENS','max_tokens','length'):
            message = 'The target reached its output token limit before completing the answer. Try a shorter prompt or review the target generation budget in the worker configuration.'
        elif category == 'provider_incomplete_response' and completion in ('SAFETY','BLOCKLIST','PROHIBITED_CONTENT','SPII','prompt_blocked','refusal'):
            message = 'The provider blocked or stopped this response. Try a different permitted prompt; no truncated answer was used for identification.'
        else:
            message = PROVIDER_HINTS[category]
    else:
        message = JOB_ERRORS.get(code, 'The job could not finish. Check the local API and worker terminals.')
    return message + ' No automatic resubmission.'


JUDGE_HINTS = {
    'judge_credentials': 'The judge credential is missing. Configure GEMINI_API_KEY in the worker terminal.',
    'judge_http_401': 'The judge rejected its API key. Check GEMINI_API_KEY in the worker terminal.',
    'judge_http_403': 'The judge denied access. Check key permissions and model access.',
    'judge_http_429': 'The judge hit a rate limit or quota. Check the judge account before retrying manually.',
    'judge_http_400': 'The judge rejected its request. Verify the configured judge model and request format.',
    'judge_http_404': 'The judge model route is unavailable. Check the worker configuration.',
    'judge_timeout': 'The judge timed out. Check the network and provider status.',
    'judge_connection': 'The judge connection failed. Check network access.',
    'judge_incomplete': 'The judge returned an incomplete result. Check the judge generation budget and worker logs.',
    'judge_invalid_json': 'The judge did not return valid structured identification evidence. Check the worker logs.',
    'judge_missing_text': 'The judge returned no usable text. Check the worker logs.',
}


def judge_error_message(category):
    return JUDGE_HINTS.get(category, 'Harness could not produce usable identification evidence. Check the worker terminal.')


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

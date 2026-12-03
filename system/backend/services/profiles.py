"""Server-owned review profiles. Never accept a path or artifact name from HTTP."""
import os
from pathlib import Path
from ...fingerprinting.config import load_pipeline_config
from ...fingerprinting.registry import ArtifactRegistry
from ...fingerprinting.model_catalog import ModelCatalog

ROOT = Path(__file__).resolve().parents[2]
# Explicit allowlist, maintained by the operator when reviewing new artifacts.
PROFILES = {
    'sequential_v311': ('live_sequential_v311.yaml', 'Sequential — RF → Harness → LoRA', 6, True, True, ('random_forest/v3','harness/v3','lora/v311')),
    'rf_v3': ('live_rf_v3.yaml', 'Random Forest V3', 5, False, False, ('random_forest/v3',)),
    'harness_v3': ('live_harness_v3.yaml', 'Agentic Harness V3', 6, True, True, ('harness/v3',)),
    'lora_v311': ('live_lora_v311.yaml', 'LoRA V3.11', 6, False, False, ('lora/v311',)),
}

def profile_path(profile, root=ROOT):
    return Path(root) / 'config/experiments' / PROFILES[profile][0]

def profile_snapshot(profile, root=ROOT):
    """Pin config and manifests at submission; no deserialization or provider calls."""
    _,_,_,_,_,expected = PROFILES[profile]
    root = Path(root)
    reg = ArtifactRegistry(root, ModelCatalog.from_file(root/'catalog/models.json'))
    cfg = load_pipeline_config(profile_path(profile, root), reg)
    ids = tuple(m.artifact_id for m in cfg.stage2.methods)
    expected_mode = 'single' if len(expected)==1 else 'sequential_threshold'
    from ...fingerprinting.first_pass import THRESHOLDS
    if expected_mode == 'sequential_threshold' and tuple(m.threshold for m in cfg.stage2.methods) != THRESHOLDS:
        raise ValueError('Sequential profile thresholds do not match reviewed configuration')
    if ids != expected or cfg.stage2.mode != expected_mode or cfg.stage1.enabled or cfg.cards_enabled:
        raise ValueError('Profile does not match the reviewed selection')
    return {'id':profile, 'config_sha256':cfg.config_sha256,
            'manifests':{aid:reg.get(aid).manifest_sha256 for aid in ids}}

def profile_supported_models(profile, root=ROOT):
    """Metadata-only union of exact candidate labels for the selected profile.

    This describes classifier coverage, not artifact readiness or provider access.
    """
    root = Path(root)
    reg = ArtifactRegistry(root, ModelCatalog.from_file(root/'catalog/models.json'))
    return frozenset(model for aid in PROFILES[profile][5]
                     for model in reg.get(aid).supported_models)


def validate_consent(profile, judge):
    if profile is None: return
    _,_,_,has_harness,requires_judge,_ = PROFILES[profile]
    if (judge and not has_harness) or (requires_judge and not judge):
        raise ValueError('Profile and external judge consent are incompatible')

def profile_rows():
    return [{'Profile': k, 'Description':v[1], 'Maximum probes':v[2],
             'External judge':'Required' if v[4] else 'Optional' if v[3] else 'None',
             'Artifacts': ', '.join(v[5])} for k,v in PROFILES.items()]


class ProfileJudgeUnavailable(ValueError):
    """Fixed, credential-free diagnosis for worker judge setup."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def make_worker_profile(profile, judge_requested, *, allow_live_judge=False, preflight_lora=False):
    """The same operator-gated construction used by the worker and local preflight."""
    from .stage2 import make_stage2_gateway
    validate_consent(profile, judge_requested)
    if judge_requested and not allow_live_judge:
        raise ProfileJudgeUnavailable('JUDGE_OPERATOR_DISABLED')
    if judge_requested and not os.environ.get('GEMINI_API_KEY','').strip():
        raise ProfileJudgeUnavailable('JUDGE_CREDENTIAL_MISSING')
    if profile in ('lora_v311','sequential_v311') and os.environ.get('SYSTEM_ENABLE_EXPERIMENTAL_LORA')!='1':
        raise ProfileJudgeUnavailable('LORA_OPERATOR_DISABLED')
    if profile in ('lora_v311','sequential_v311'):
        import re
        reg=ArtifactRegistry(ROOT, ModelCatalog.from_file(ROOT/'catalog/models.json'))
        if not re.fullmatch('[0-9a-f]{40}',str(reg.get('lora/v311').options.get('base_model_revision') or '')):
            raise ProfileJudgeUnavailable('LORA_BASE_UNBOUND')
    selected = make_stage2_gateway(profile_path(profile), live_judge=judge_requested)
    # Standalone LoRA is preflighted; in a real sequential job do NOT load or
    # score LoRA if an earlier method succeeds. The offline checker preflights all.
    if preflight_lora or profile=='lora_v311':
        for method in selected.workflow.pipeline.stage2.identifiers:
            if method.name=='lora':
                try: method.preflight()
                except Exception: raise ProfileJudgeUnavailable('LORA_INFERENCE_UNAVAILABLE') from None
    if judge_requested:
        env = {'google': 'GEMINI_API_KEY', 'openai': 'OPENAI_API_KEY'}[selected.judge]
        if not os.environ.get(env, '').strip():
            raise ProfileJudgeUnavailable('JUDGE_CREDENTIAL_MISSING')
    return selected

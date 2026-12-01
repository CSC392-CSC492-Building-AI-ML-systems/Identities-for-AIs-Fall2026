"""Server-owned review profiles. Never accept a path or artifact name from HTTP."""
import os
from pathlib import Path
from ...fingerprinting.config import load_pipeline_config
from ...fingerprinting.registry import ArtifactRegistry
from ...fingerprinting.model_catalog import ModelCatalog

ROOT = Path(__file__).resolve().parents[2]
# Explicit allowlist, maintained by the operator when reviewing new artifacts.
PROFILES = {
    'combined_v2': ('live_stage2_review.yaml', 'RF + Harness V2 (closed set)', 6, True, False, ('harness/v2','random_forest/v2')),
    'rf_v2': ('live_rf_v2.yaml', 'Random Forest V2 (closed set)', 5, False, False, ('random_forest/v2',)),
    'harness_v2': ('live_harness_v2.yaml', 'Agentic Harness V2 (closed set)', 6, True, True, ('harness/v2',)),
    'combined_v3': ('live_stage2_open_set_v3.yaml', 'RF + Harness V3 (experimental unseen)', 6, True, False, ('harness/v3','random_forest/v3')),
    'rf_v3': ('live_rf_v3.yaml', 'Random Forest V3 (experimental unseen)', 5, False, False, ('random_forest/v3',)),
    'harness_v3': ('live_harness_v3.yaml', 'Agentic Harness V3 (experimental unseen)', 6, True, True, ('harness/v3',)),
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
    expected_mode = 'single' if len(expected)==1 else 'fallback'
    if ids != expected or cfg.stage2.mode != expected_mode or cfg.stage1.enabled or cfg.cards_enabled:
        raise ValueError('Profile does not match the reviewed selection')
    return {'id':profile, 'config_sha256':cfg.config_sha256,
            'manifests':{aid:reg.get(aid).manifest_sha256 for aid in ids}}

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


def make_worker_profile(profile, judge_requested, *, allow_live_judge=False):
    """The same operator-gated construction used by the worker and local preflight."""
    from .stage2 import make_stage2_gateway
    validate_consent(profile, judge_requested)
    if judge_requested and not allow_live_judge:
        raise ProfileJudgeUnavailable('JUDGE_OPERATOR_DISABLED')
    selected = make_stage2_gateway(profile_path(profile), live_judge=judge_requested)
    if judge_requested:
        env = {'google': 'GEMINI_API_KEY', 'openai': 'OPENAI_API_KEY'}[selected.judge]
        if not os.environ.get(env, '').strip():
            raise ProfileJudgeUnavailable('JUDGE_CREDENTIAL_MISSING')
    return selected

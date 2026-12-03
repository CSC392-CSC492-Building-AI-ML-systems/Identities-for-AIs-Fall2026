"""Offline preflight of a selected live profile; no jobs or provider requests."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from importlib.metadata import version, PackageNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from system.backend.services.profiles import (PROFILES, ROOT, profile_snapshot,
    make_worker_profile, ProfileJudgeUnavailable)
from system.fingerprinting.registry import ArtifactRegistry
from system.fingerprinting.model_catalog import ModelCatalog


def check_profile(profile, *, live_judge=False):
    result = {'profile': profile, 'external_judge_requested': live_judge,
              'python': sys.version.split()[0], 'packages': {}, 'ready': False,
              'artifacts': {}, 'provider_requests': 0}
    for package in ('scikit-learn', 'numpy', 'pandas', 'joblib', 'PyYAML'):
        try:
            result['packages'][package] = version(package)
        except PackageNotFoundError:
            result['packages'][package] = 'missing'
    phase = 'profile_metadata'
    try:
        snapshot = profile_snapshot(profile)
        result['snapshot'] = snapshot
        registry = ArtifactRegistry(ROOT, ModelCatalog.from_file(ROOT/'catalog/models.json'))
        phase = 'artifact_readiness'
        for aid in snapshot['manifests']:
            r = registry.readiness(aid)
            result['artifacts'][aid] = {'ready': r.ready, 'missing_files': list(r.missing_files),
                'checksum_failures': list(r.checksum_failures), 'unchecksummed_files': list(r.unchecksummed_files)}
        if not all(r['ready'] for r in result['artifacts'].values()):
            result['category'] = 'ARTIFACT_NOT_READY'
            return result
        if PROFILES[profile][4] and not live_judge:
            result['category'] = 'JUDGE_OPERATOR_DISABLED'
            return result
        phase = 'gateway_construction'
        gateway = make_worker_profile(profile, live_judge, allow_live_judge=live_judge, preflight_lora=True)
        result['judge_mode'] = gateway.judge
        for adapter in gateway.workflow.pipeline.stage2.identifiers:
            if adapter.name != 'random_forest':
                continue
            # RF panel weights load lazily during inference; verify that ABI here too.
            phase = 'rf_weight_loading'
            from system.fingerprinting.adapters import rf_panel_features, rf_features
            root = adapter.manifest.directory
            result['rf_feature_sources_match'] = all((root/name).read_bytes() == Path(module.__file__).read_bytes()
                for name, module in [('feature_extractor.py', rf_panel_features), ('base_text_features.py', rf_features)])
            result['rf_expected_sklearn'] = adapter.manifest.options.get('sklearn_version')
            adapter._load()
        result['ready'] = True
        result['category'] = 'READY'
    except ProfileJudgeUnavailable as exc:
        result['category'] = exc.code
    except Exception as exc:
        result['category'] = 'CHECK_FAILED'
        result['phase'] = phase
        # Exception messages are deliberately not exported; dependency/version, file and hash
        # diagnostics above are sufficient for the common failure modes.
        result['exception_type'] = type(exc).__name__
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--allow-live-judge', action='store_true', help='Check judge configuration and presence of key, without contacting it')
    args = parser.parse_args(argv)
    result = check_profile(args.profile, live_judge=args.allow_live_judge)
    print(json.dumps(result, indent=2))
    return 0 if result['ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

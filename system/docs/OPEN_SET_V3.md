# F8 — RF V3 and Harness V3 open-set experiment (2026-12-01)

## Scope and decisions

The supplied fingerprint_retrain.zip has 16 identities and 8,613 raw rows. Keep the original records and model labels in research storage, but hold out Claude Haiku 5.5, GPT-6.1 Terra, GPT-6 Luna, Llama 3.2 1B, Qwen2.5 3B and Gemma 3 1B entirely from both methods' fitting/reference data, query selection and threshold calibration. In evaluation, the correct output for these six is the single `unseen` outcome. This is open-set rejection, not a supervised eleventh class. A pooled outlier-exposure classifier is an alternative future experiment and would require new model-disjoint evaluation identities. The original V2 artifacts and default worker profile are unchanged; V3 is not published/activated. Gemini Pro is absent from this dataset. Do not compare 10-label V3 directly with the 17-label V2 historical closed-set metrics.

Raw records are separated into immutable known and evaluation-only unseen snapshots. The unseen snapshot retains persona partitions solely for comparable evaluation slices; **none** of its train/calibration/validation-named partitions may be used for training. The orchestrator rejects evaluation-only snapshots. The six shared probe IDs are used because all six unseen models only have those prompts. Known-model data with other probe IDs is retained, not discarded from raw storage. Future expanded query panels require comparable new unseen data and may require a revised live budget. The known split uses four training personas (BK1, BK2, P01, P13), BK3 for validation, P12 for calibration, BK4/P15 for test. Group by model, persona and sample index, using complete recorded probe panels only. Do not interpret reconstructed panels as independent live sessions. Completed blank answers remain evidence under the existing eligibility policy; failed attempts are excluded. Confirm collection prompt text and generation conditions match the artifact definitions before using live results as evidence. Historical overlapping records have not been independently certified as held out.

## Build and result

The ordinary training orchestrator produced registered candidates `random_forest/v3` and `harness/v3` from `collector_raw/retrain-2026-12-01-known`, split `six_probe_persona_v1`. Greedy selection (100 trees, seed 42, balanced classes) uses 120 known training traces and 30 known validation traces. Fixed ordered panel: LM-06, LM-05, LM-01, V1-15, I2. Validation closed-set candidate accuracy 30/30 (selection data, not test evidence). The RF adapter returns no candidate ID when maximum raw class score is strictly below 0.26. This threshold was frozen using 30 known calibration traces and a chosen experimental target of at most 10% calibration rejection (3/30 rejected); it is NOT a calibrated probability of correctness. Neither held-out identity nor test data informed selection or threshold. The new Harness uses 480 training references (10 models x 6 probes x 8 references), the existing six prompts and a revised judge instruction explicitly allowing Unknown for an unseen version of a familiar family. It outputs no individual model ID for explicit Unknown; mock responses and errors are distinct from unseen. Real judge performance is unmeasured. Both methods remain review-only.

Main held-out persona cohort: 60 known + 36 unseen traces. RF closed-set known accuracy 53/60 (88.33%); with rejection known exact 51/60 (85%), known false rejection 4/60 (6.67%), unseen recall 14/36 (38.89%), unseen falsely matched 22/36 (61.11%), combined correct 65/96 (67.71%), macro F1 0.7373. Across all 144 unseen traces (including personas used for known training) 62/144 (43.06%) rejected. This is weak unseen recall, not deployment-ready; false matches are not confirmations. Six hidden identities are excluded from candidate labels, but false matches to known identities still occur. There were no RF replay errors. Real Harness judge accuracy was not measured; mock smoke 4/4 processed, no accuracy claim. No paid requests were made. See `reports/retrain_v3_open_set.json`, `reports/retrain_v3_harness_mock.json`, `reports/retrain_v3_query_selection.json`, and `reports/retrain_v3_training.json`.

## Installation and reproduction (PowerShell, repository root)

Extract the incremental ZIP over F6.2 after backing up local/team changes. Preserve `.local`, keys, databases, and the environment. No replacement of V2 files. Existing sklearn 1.8.0 is required by the RF manifest. Do not blindly overwrite a concurrently edited registry; merge the two new entries. Verify:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -B -m unittest tests.core.test_open_set_v3 tests.core.test_registry_config tests.core.test_research_dashboard -v
python -B system/run.py config config/experiments/live_stage2_open_set_v3.yaml --require-ready
python -B system/tools/evaluate_open_set.py --all-unseen-personas --output local_rf_v3_replay.json
python -B system/tools/evaluate_open_set.py --artifact harness/v3 --max-cases 4 --output local_harness_v3_mock.json
```

The included artifacts are already built. To train again, copy `system/config/training/retrain_open_set_v3.json` to a new configuration with fresh artifact IDs; the existing v3 IDs are intentionally immutable. To reproduce from supplied snapshots, use the same method parameters and known split. The following commands use paths relative to system/:

```powershell
python -B system/run.py training plan --config config/training/retrain_open_set_v3.json
# Existing V3 versions will be blocked; run with your new candidate configuration:
python -B system/run.py training run --config config/training/retrain_open_set_v4.json --approve-dataset --register-candidates
```

Harness may reuse an identical reference artifact instead of creating a duplicate. The new evaluator supports an explicit artifact and unseen dataset/split. Use new output names; no overwrite. Do not use the historical release workflow's closed-set gate to publish this reduced-label/open-set experiment. Define an open-set release gate separately. The four mock cases are plumbing only, not balanced performance. For a separately authorized, potentially billable real judge replay, set the configured worker-side judge credential (e.g. GEMINI_API_KEY for Google), confirm the provider routing ID, and use:

```powershell
python -B system/tools/evaluate_open_set.py --artifact harness/v3 --max-cases 16 --allow-live-judge --output local_harness_v3_judge_smoke.json
```

This uses recorded target answers and reference examples, zero target requests and up to 16 attempted judge calls. Review consent/privacy before sending reference/probe text. An incomplete/errored run is not a complete performance measurement. For a full matched-cohort real judge experiment, use `--max-cases 96` only after smoke verification and explicit approval for the cost. Never use mock outcomes as correct unseen results.

To test V3 in the live application, restart the worker with the separate profile (API server and frontend as before; stop any other worker first). Default V2 worker command remains unchanged.

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --pipeline-config system/config/experiments/live_stage2_open_set_v3.yaml
```

Harness is mock by default and requires `--allow-live-judge`, its separate configured credential and per-job frontend consent to produce real judge evidence. Live target budget remains up to six independent fingerprinting queries + initial answer, optional one judge call; no ordinary reply/history enters classification. A rejected candidate has status `unseen`, null candidate ID and no fabricated card. A known/unseen disagreement is displayed as disagreement. The default profile and reviewed deployment baseline are not altered. Historical offline demonstration remains V2. Research dashboard > Evaluation and models > `retrain_v3_open_set.json` shows pooled metrics, and Query optimization > `retrain_v3_query_selection.json` shows the actual greedy rounds.

## Next steps

1. Verify this update locally; do not promote V3 automatically. Preserve the current profile until review.
2. Run authorized real Harness on the same frozen primary cohort, report exact known accuracy, unseen recall, false matches/rejections, no predictions/errors and cost. Compare methods at matched coverage and probe budgets.
3. Collect new held-out model identities and independent sessions, including a previously unseen family and all candidate prompt IDs. For improved open-set RF, perform model-disjoint nested validation using development known identities as pseudo-unknowns, test margins/novelty scores and supervised pooled outlier exposure as separate strategies, compare risk/coverage. Do not tune on the now-observed six-model test results and call those results independent. Define target known accuracy and unseen false-match limits before new test.
4. Verify teammate LoRA checkpoint, probe-only ABI and model-disjoint split. Add an explicit unseen outcome under the same evaluation contract; do not activate the legacy initial-response adapter.
5. Resume F6.3 read-only registry dashboard, F7 polish and controlled classifier promotion/rollback. Add an open-set-aware publication gate that intentionally permits reviewed support-set changes, never counts abstention/errors as unseen, and preserves the old profile on failed gates. Automate repeatable approved candidate creation/evaluation later, not unchecked online learning.

Verification: 42 targeted tests (new open-set, registry, dashboard) passed locally on Linux. Both artifacts passed readiness; replay reproduced the results and 4 mock Harness cases completed without errors. An additional larger regression batch exceeded the execution time limit; full historical suite, Windows/graphical and real provider/judge verification remain outstanding.

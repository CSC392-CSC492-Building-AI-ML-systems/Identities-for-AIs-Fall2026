# Final sequential identification — integration and verification

## Scope

Authoritative baseline: `Identities-for-AIs-Fall2026-aayush-combined-system.zip`. Imported Joshua's `threshold-calibrationFinal` branch's two calibration scripts, three original reports and Gemini judge token increase (2048 → 4096). Restored the ten-class LoRA V3.11 checkpoint, probe-only runtime, notebook and settings persistence selectively from the prior integrated work. Preserved group card lookup, new model cards, backend and keyless Ollama changes. No RF V4 or extra management UI restored.

Exactly four live API profiles: `sequential_v311`, `rf_v3`, `harness_v3`, `lora_v311`. The original integration exposed all four in chat; the final reviewer update restricts new chat submissions to `sequential_v311`. The three standalone methods remain available to API clients. Retired combinations cannot be selected through the live HTTP API. Historical artifacts/configurations and the recorded RF V2/mock-judge demo remain for reproducibility. All identity outcomes are review-only, not verified identity or automatically confirmed drift.

## Policy

RF V3 max probability >= 0.45 → valid known candidate; otherwise Harness V3 valid candidate and fit score >= 0.85; otherwise LoRA V3.11 highest mean nonblank probe probability >= 0.65. A valid low final score yields `unseen`, missing/invalid/error final evidence yields `needs review`. Earlier failure/abstention hands off, and later methods are skipped on first qualifying candidate. No global change to standalone rejection (RF 0.26, LoRA 0.80). Probe cache: 5 additional requests for RF early exit, at most 6 otherwise; normal chatbot request not included. Harness is called only when reached and LoRA loads lazily if reached. Real judge consent and operator configuration are required in advance for sequential jobs. A failed later stage may occur after earlier paid requests, so run the full profile preflight first. No retries or automatic promotion. Scores are not interchangeable calibrated probabilities.

## Research provenance

Original reports live under `system/reports/threshold_v311/`. The requested `first_pass` comparison is in `test_results.json` → `exploratory_comparisons`: RF 0.45 → Harness 0.85 → LoRA 0.65, known 55/60, unseen 17/36, overall 72/96; unseen false acceptance 19/36. This is not the top-level calibration-selected `final_gate` LoRA → Harness → RF configuration. The 75% result is test-selected exploratory evidence, not independent validation. The shared cohort also overlaps the reconstructed LoRA training set (223/360 known probe records, 58/60 known panels). The RF and Harness manifest digests, 96 case IDs, split and dataset digests, and the eight supplied LoRA file digests match the original report. Its reconstructed base revision is `8faed761d45a263340a0528343f099c05c9a4323`; the actual training commit remains undocumented. The original per-method score caches are not included, so exact 75% replay was not performed. The Research dashboard shows the requested row, not the top-level alternative.

## Local use

Follow the root README for dependencies, local developer token and encryption key, Qwen base revision binding, judge key and three service launch commands. Run `python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge` with the LoRA environment opt-in and judge credential before using sequential. This does not make paid target or judge calls. A locally bound manifest is machine-specific and should not be replaced unnecessarily; this integration adds the previously absent V3.11 directory. Preserve `.local`, your credentials and existing database when applying the update.

## Reproducing Joshua's experiment

The original scripts are retained unchanged. Their local input layout expects the eight original adapter files (not the integration manifest or probe panel). From the repository root in PowerShell:

```powershell
$dst = 'system/.local/lora_v311_submission'
New-Item -ItemType Directory -Force $dst | Out-Null
$files = 'README.md','adapter_config.json','adapter_model.safetensors','chat_template.jinja','labels.json','rejection_config.json','tokenizer.json','tokenizer_config.json'
foreach ($f in $files) { Copy-Item "system/models/lora/v311/$f" $dst }
python -B system/tools/threshold_open_set.py collect --method random_forest --partition test
python -B system/tools/threshold_open_set.py collect --method lora --partition test --base-revision 8faed761d45a263340a0528343f099c05c9a4323
# Requires authorized Gemini judge credentials; up to 96 judge case invocations, possible charges.
# Run only with explicit approval:
# python -B system/tools/threshold_open_set.py collect --method harness --partition test --allow-live-judge
```

If all three original-format test caches are available, evaluate the fixed requested configuration without reselecting thresholds:

```powershell
python -c "from system.tools.threshold_open_set import load_predictions,evaluate; rows,_=load_predictions('test'); print(evaluate(rows,('random_forest','harness','lora'),{'random_forest':0.45,'harness':0.85,'lora':0.65},'first_pass'))"
```

Keep the original reports unchanged. The scripts' `sweep`/`test` workflow is a different operation and may overwrite report files; do it in a separate research checkout if needed. Recover the original caches if possible rather than paying for fresh judge calls. New judge predictions may differ. No target calls are required for recorded replay.

## Verification

234 focused automated tests passed (14 new sequential tests and 220 existing regressions), including policy parity with Joshua's function, equality boundaries, actual RF V3 recorded replay through HTTP/worker, shared probe cache/short circuit, synthetic Harness and LoRA decisions, final missing/error distinction, settings persistence, profile allowlist and group card fallback. Actual adapter integrity and RF V3 readiness passed. No external API requests. Actual neural inference, real judge replay, Windows/Streamlit browser validation and the entire historical test suite remain unverified.

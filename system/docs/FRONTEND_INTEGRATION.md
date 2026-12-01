# F2–F3: integrated Streamlit prototype

The active frontend is `system/frontend/demo_ui/app.py`. It retains the original team's navy/light theme, heading/step styling and project name, but replaces the old direct Agentic bridge with the local Stage 2 API. The original app, bridge, requirements and Bash launcher are preserved byte-for-byte as `.source` files in `upstream/`; the original README and archived test remain. No registered artifacts, raw datasets, collector configuration or authoritative cards are changed.

## Offline mode — no API, GPU, database or credentials

From repository root in PowerShell, activate the existing compatible environment (e.g. `.venv-lora`) or create one with Python 3.11+. Install:

```powershell
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open http://127.0.0.1:8501. Alternatively run `./system/frontend/demo_ui/run_demo.ps1` in PowerShell (or Bash launcher). If PowerShell blocks the script, use the direct command above. Select Offline demonstration, source model, persona and sample index. Expand the recorded responses if desired and press Run offline fingerprinting. Results stay visible on reruns only for the same trace. Restart the frontend if the registered dataset or configuration changes (the verified trace index is cached in memory). No external target or judge requests; the initial answer is synthetic and Harness is an abstaining mock. The existing real RF v2 is executed through the Factory. All 408 reconstructed traces (17 identities, 8 personas, 3 samples) are available. The registered raw snapshot and split are verified; each trace uses its own model/persona/sample/settings, without imputation. Recorded blanks without errors are represented explicitly. The replay uses the same `PromptAnalysisService` and `summarize_stage2_result` as the HTTP worker, but is local/in-process rather than a live HTTP job. The recorded source label is displayed only as demo ground truth, never passed to the classifier. This is not an independent evaluation. The synthetic initial reply cannot be used for LoRA evaluation, so the replay rejects profiles selecting LoRA. The CLI `python system/tools/demo_stage2_replay.py` now reuses this service.

## Live mode — local FastAPI and Stage 2 worker required

Use the same compatible virtual environment in three PowerShell terminals. If not already provisioned, run the following once; re-running auth rotates the token, and the crypto helper preserves an existing key. Keep secrets private.

```powershell
python -m system.backend.security.setup_dev_auth --user developer
python -m system.backend.security.setup_dev_crypto
```

Terminal A:

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Terminal B:

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```

Terminal C: launch Streamlit as above. Select Live analysis, enter the local development bearer token in the sidebar, and optionally check API capabilities. This check does not attest worker liveness. Supply an authorized OpenAI provider routing ID (or an existing owned deployment ID), the corresponding target API key, a prompt, and explicit authorization of costs. Submit once. The frontend uses `POST /api/v1/fingerprint/live-jobs` with `mode: live_stage2_review`, `use_stage1: false`; it polls the corresponding GET every two seconds while queued/running. Pause/resume polling, manually refresh, or resume a saved job ID. Stopping polling does not cancel a job. Do not resubmit after an uncertain POST failure; consult the backend first. A token change clears cached live job state. The password form clears on submission; Streamlit and Python memory are not secure deletion. Credentials are not printed or written by the UI. The bridge is fixed to localhost, disables proxies/redirects, omits response error bodies and raw research reports, and does not retry POSTs.

Default real target requests (up to seven) may cost money. Default judge is mock; real judge calls additionally require explicit job consent AND worker `--allow-live-judge` with a separately authorized configured judge key. See `BACKEND_STAGE2_REVIEW.md`; verify the configured judge model/permissions before using it. Live target provider transport is still OpenAI-only. Empty live responses are still rejected by the provider path; offline replay preserves eligible blanks. No production auth/TLS or remote hosting is supported. Do not expose either server publicly.

## Result contract

The application shows per-method artifact IDs, statuses, candidate identities, raw score and score type, number of shared probes, agreement and judge mode. It never shows a classifier candidate as a confirmed identity or change. No 70% fit threshold, no automatic promotion. For linked jobs the pinned baseline is displayed; registration, reviewed history, candidate-card lookup and reviewed card comparison are F4, not implemented in this frontend yet. The original two-page registration flow is retained in archived source, not in the active frontend. Stage 1 and actual new LoRA training remain deferred.

## Verification and limitations

- 70 targeted tests passed (`tests.core.test_frontend_integration`, `test_backend_stage2`, `test_rf_panel`, `test_factory`, `test_pipeline`), including 8 new integration tests. Actual RF checkpoint used. TestClient bridges the actual FastAPI app and isolated worker through the frontend HTTP client; external target replaced with stored answers. Cross-user job access is rejected, redirects and automatic POST retries disabled, secret-bearing error body redacted. No paid API calls.
- CLI replay returns Claude Haiku 4.5 candidate with score 0.35, seven replayed queries, zero external requests, no accepted identity. Separate test passed with an eligible blank in an RF-selected probe.
- Streamlit is not installed here; package installation was attempted but the environment's package index did not provide it. No interactive rendering, browser, or Streamlit fragment/widget test was performed. Validate the launch and controls on a machine with Streamlit installed. Full historical/core suite not rerun for this update.
- Next: F4 connect deployment registration/history and card endpoints; F5 authorized real target and judge tests (including refusal and empty response semantics); F6 browser-level tests and launch verification; F7 final demo. Review 899 new Gemma records, card edits, collector routing separately; not merged.

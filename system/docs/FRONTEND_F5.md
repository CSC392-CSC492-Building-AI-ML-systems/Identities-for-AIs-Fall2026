# F5 — Live target transports and opt-in judge validation

## Status and scope

This release implements the four Stage 2 target routes (OpenAI Responses, Anthropic Messages, Google generateContent, local Ollama chat), explicit completed blank observations, provider routing in the existing encrypted job queue and deployment UI, and bounded v2 Harness judge calls. **No real target or judge service has been called.** All tests use HTTP doubles or recorded evidence. F5 live validation is still open. Stage 1, actual LoRA fine-tuning, acceptance calibration, unknown-family detection and production authentication remain deferred. The original OpenAI-only synchronous and legacy mock-judge paths remain compatible; additional providers require `live_stage2_review`.

Target implementation uses fixed origins, no user-provided URL, no automatic redirects/retries, 25-second HTTP timeout, 512 output-token cap per target request, and no tools. Routing IDs are separate from inferred identity. Ollama uses `127.0.0.1:11434`, requires an already-running local server and available model, and never receives a cloud key; it may be slow on CPU, and server-side cloud routing is outside this prototype's control. Google requires a bare model ID (no `models/` prefix). Native Anthropic/Google/Ollama REST contracts are deliberately separate from the older collector's research chat-completions/retry code. Model availability and permissions are not verified by registration. Supported providers in capabilities describe API support, not worker or provider liveness.

Explicit text fields on successful final responses can be empty or whitespace and are marked `Observation.completed_blank`; actual nonempty OpenAI refusal text is preserved on Stage 2. Missing or ambiguous text, reasoning-only output, blocked/truncated/incomplete responses, tool calls and non-2xx responses fail instead of becoming blank evidence. Each query is stateless; the same target route and credentials are used for all probes, not an actual persistent chatbot session. The 512-token bound may cause truncation for reasoning models; the collector used different settings, so live distribution shift remains unmeasured. Failed probes are not retried. No identity accepted; no automatic baseline update.

For the catalog-reference v2 Harness worker only, a separate bounded HTTPX judge transport replaces the pinned helper's retrying request function at runtime. The pinned artifact files, reference data, prompts and post-processing are unchanged. Judge route is taken from trusted artifact configuration; currently `google` / `gemini-3.8-flash`, not an independently verified accessible model ID. Google uses OpenAI-compatible chat completions; OpenAI uses Chat Completions. One request for the current pinned v2 algorithm, 90-second HTTP timeout, maximum 2048 completion tokens, no retry, redirects or implicit proxy. A malformed/empty/unfinished judge response cannot be treated as a valid judge result. Actual judge costs depend on the large reference input and provider prices. Target and judge keys are separate; per-job consent and explicit worker enablement are both required. Do not transfer confidential prompts/references without permission. Legacy v1 judge transport is unchanged and outside this F5 path.

Provider documentation consulted: https://docs.anthropic.com/en/api/messages ; https://ai.google.dev/api/generate-content ; https://docs.ollama.com/api/chat . Existing OpenAI Responses implementation retained with explicit completed-text parsing. These contracts do not verify availability of any configured model.

## Windows PowerShell: local smoke before live requests

Extract the root F5 incremental ZIP into your F4 checkout (or use complete root release). Keep your `.git`, virtual environment, local DB and credentials. No API keys or databases are shipped.

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
python system/tools/repair_rf_f4.py
python -B -m unittest tests.core.test_frontend_f5 -v
python system/tools/demo_stage2_replay.py
```

If the repair script reports line ending changes only, `python system/tools/repair_rf_f4.py --apply` restores exact F4 bytes. If it reports blocked files, review differences first. `.gitattributes` prevents future Git line-ending conversion of protected datasets/artifacts/feature code/selection report; it does not retroactively repair existing files. Do not edit manifest hashes.

If local credentials do not already exist, run `python -m system.backend.security.setup_dev_auth --user developer` and `python -m system.backend.security.setup_dev_crypto`; retain token privately. Do not regenerate an existing encryption key or rotate a working token unnecessarily.

## Live test A: actual target, mock judge

Only run if you have authorized access and accept possible charges. Use a nonconfidential test prompt and a known accessible routing ID. Choose a small target first. Open three terminals from root, activate your environment in each. Terminal A:

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Terminal B:

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```

Terminal C (CLI is useful even before browser testing):

```powershell
python -m system.backend.dev_live_job_client --stage2 --provider openai --model YOUR_ACCESSIBLE_MODEL_ID --timeout 600
```

Replace provider with `anthropic`, `google` or `ollama` as appropriate. For a linked job use `--deployment-id YOUR_DEPLOYMENT_UUID` instead of `--model` and specify its provider. CLI prompts for token, prompt and target key without echoing key; Ollama does not request a key. Alternatively run `python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false`; choose Live analysis, target provider/routing ID or owned deployment, and authorize target requests. Leave external judge unchecked. Up to seven target requests (one initial, six shared probes), zero external judge calls. The RF uses five of the six probe responses. A completed result is not necessarily a successful prediction; inspect method status. A failed request may still have incurred costs; do not automatically resubmit.

## Live test B: actual judge

Review reference-data transfer permission and provider costs first. Stop the Stage 2 worker and restart it with the separate judge credential in its environment. For the shipped Google judge profile, in PowerShell:

```powershell
$judgeSecret = Read-Host 'Google judge API key' -AsSecureString
$env:GEMINI_API_KEY = ([System.Management.Automation.PSCredential]::new('judge', $judgeSecret)).GetNetworkCredential().Password
Remove-Variable judgeSecret
python -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

Use the same authorized CLI command with `--allow-live-judge`, or explicitly consent in Streamlit. Both gates are required; otherwise a consenting job with no enabled judge fails before target calls. The judge model is pinned in the Harness manifest; if it is unavailable, do not edit the artifact in place. Build/register a new version with an accessible judge and select its review profile. Remove the judge environment variable after stopping the worker (`Remove-Item Env:GEMINI_API_KEY`). Use a separate credential/account where possible. No claim of judge accuracy from a single smoke test.

## Validation and next steps

- 89 backend tests passed after final schema changes; 37 frontend tests passed (21 in F5 module, including 11 inherited Stage 2 tests and 10 new tests). Tests used actual RF v2 weights with simulated provider HTTP payloads; 7 requests per complete analysis, no live calls. Native text/blank/refusal/incomplete/error/redirect checks and actual pinned v2 worker with one mocked judge HTTP response passed.
- F4 repair dry-run: all 38 hashes match. Existing artifact/dataset/card files remain unchanged. Full core test run exceeded the tool timeout during historical RF parity; do not report it as passed. Existing SQLite resource warnings remain. No Streamlit browser rendering test, Windows GPU/CPU provider performance test, or real API test here.
- F5 live acceptance: run a real authorized target first (mock judge), then a real authorized judge, inspect method statuses, query count and candidate card; record provider/model IDs, timing and sanitized errors without keys or private responses. Judge transport change may invalidate previous source/dependency-pinned release evidence; regenerate review evidence before publication, never rewrite hashes to force a pass.
- F6: local Streamlit rendering/form/polling/PowerShell launch tests, usability. F7: reproducible offline + optional authorized live demonstration. Historical card/data reconciliation remains open.

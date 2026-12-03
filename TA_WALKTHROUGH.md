# Identities for AIs — TA marking walkthrough

**CSC398 · Fall 2026 | Model Change Monitor | Final release candidate**

This guide is a feature-by-feature companion to the [root README](README.md). Place it in the repository root so the relative links work. It is intended for a TA to verify the team's work without having to discover the interface, source files or API contracts independently. The tests below are suggested evidence of functionality, not a proposed grading rubric or a claim that every test has already passed on the reviewer’s machine.

## 1. Suggested marking route

| Order | Section | What is demonstrated | Requirements |
|---|---|---|---|
| 1 | 2–3 | Installation, automated checks, offline replay, expected/candidate cards | No provider credentials or GPU |
| 2 | 4 | Registry, card research, supported identities, evaluation dashboard | No provider credentials |
| 3 | 5–6 | Live chatbot, independent probes, all four identification profiles, UI behavior | Authorized target; judge and Qwen setup for full profile |
| 4 | 7 | Persistent deployment history and documented change comparison | Local bearer token; no provider call for history alone |
| 5 | 8 | Direct HTTP API, validation, authentication and asynchronous jobs | Local API; live worker only for live requests |
| 6 | 9 | New-model registration, collector, dataset, training and release workflows | Offline previews/tests; write operations only in a scratch checkout |
| 7 | 10–11 | Robustness, evidence and limitations | Mostly automated tests |

**Review levels:** Offline (no external inference); Live (authorized calls, possible costs); Developer (CLI/source review; may mutate a scratch checkout). A short review can cover all six pages, offline replay, RF live and one history comparison. The full review also exercises the other three profiles and the API. Do not repeat a live job merely to obtain a particular prediction. A wrong prediction is a research-accuracy issue, not automatically a software failure.

## 2. Launch and preflight

Use the supplied complete repository plus the Windows acceptance and assistant Markdown updates if those are distributed separately. Do not apply older incremental archives over a newer release. Run from the directory containing `README.md`, `system/`, `cards/`, `tests/`. Python 3.11 or 3.12 (64-bit) is recommended. Obtain actual artifact files (not Git LFS pointers). Do not copy team credentials or `.local` databases. See [README](README.md) for macOS/Linux equivalents, troubleshooting and optional components.

### 2.0 Download trained model artifacts (Git LFS)

If reviewing the project through a GitHub checkout, ensure
Git LFS is installed and run:

```powershell
git lfs install
git lfs pull
git lfs ls-files
```

The LoRA V3.11 adapter is approximately 141 MB and is stored
using Git LFS.

After installing the Python dependencies, verify the
adapter's integrity using:

```powershell
python -B system/tools/check_lora_v311.py
```

If the repository was supplied as a complete ZIP containing
the actual model weights, the Git LFS download is unnecessary.

### 2.1 Offline or fresh installation (Windows PowerShell)

```powershell
python -m venv .venv-lora
.\.venv-lora\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r system/requirements-integrated.txt -r system/requirements-backend.txt -r system/frontend/demo_ui/requirements.txt
python -m pip check
python -B system/tools/check_live_profiles.py --profile rf_v3
python -B system/tools/check_lora_v311.py
python -B system/tools/demo_f7.py
python system/run.py test
```

Skip creation/install if a compatible environment already exists. Expect RF `READY`, LoRA bundle integrity (unbound base is normal for fresh checkout), offline demo `"passed": true`, and core tests `OK`. The core launcher isolates live credentials and storage; prefer it over raw unittest discovery. Historical Stage 1 tests are separate (`python system/run.py test --research`). Check the actual count printed by the current suite rather than relying on an older release's count.

To review offline UI and registry only, launch the frontend (terminal 3 below). No API, worker or token is needed for offline replay or local report browsing.

### 2.2 Local credentials (once, for API/live review)

```powershell
python -m system.backend.security.setup_dev_auth --user ta-review
python -m system.backend.security.setup_dev_crypto
```

Keep the printed development bearer token private. It is for this backend only. The second command creates/preserves `system/.local/dev_job.key`. Do not rotate a token unintentionally or replace an encryption key while retaining its database. A provider key is a different credential.

### 2.3 Optional full-profile setup

For LoRA/sequential, install the optional dependencies and obtain the base weights (network download, several GB storage; GPU optional but CPU can be slow):

```powershell
python -m pip install -r system/requirements-lora-v311.txt
$revision = '8faed761d45a263340a0528343f099c05c9a4323'
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-1.5B', revision='$revision', allow_patterns=['*.json','*.safetensors','*.txt'])"
python -B system/tools/check_lora_v311.py --base-revision $revision --bind
```

If already bound, use `python -B system/tools/check_lora_v311.py --smoke` instead. The binding uses the reconstructed evaluation revision, not a verified original training commit. Preserve the locally bound manifest. Harness and sequential require an authorized Gemini judge key in the worker, operator enablement and per-job consent. Do not use confidential prompts. A target key and a judge key have different purposes even if the same provider supplies them.

### 2.4 Start services (three terminals, same checkout)

**Terminal 1 — API**

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1' # only needed for full profile
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — Worker**

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1' # full profile
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Authorized Gemini judge key' -AsSecureString)).Password
python -B system/tools/check_live_profiles.py --profile harness_v3 --allow-live-judge
python -B system/tools/check_live_profiles.py --profile lora_v311
python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

For RF-only review, omit the LoRA flag, judge credential, optional preflights and `--allow-live-judge`. For the full profile, require all preflights to report `READY` before submitting. `LORA_OPERATOR_DISABLED` means the environment flag is missing in that terminal. Preflights are not paid inference tests; they do not prove provider availability.

**Terminal 3 — UI**

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1' # full profile
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Only for a scratch checkout where actual registration is desired, set `SYSTEM_ENABLE_LOCAL_MODEL_ONBOARDING=1` before starting the frontend. It is disabled by default.

Open <http://127.0.0.1:8501>. Enter the development bearer token in the sidebar for private features. Confirm <http://127.0.0.1:8000/health> reports `ok` and <http://127.0.0.1:8000/api/v1/capabilities> reports `live_jobs_available: true` and `stage2_review_jobs_supported: true` for configured API. The latter is not a worker heartbeat. API docs are at <http://127.0.0.1:8000/docs>. Keep all services bound to localhost. Restart all services after installing backend updates; additive migrations should preserve existing job history. No public service is provided by this guide.

## 3. Offline demonstration (no credentials)

UI → **Offline demonstration**. This is repeatable recorded response replay using **RF V2**, mock Harness judge and a synthetic initial answer, not the final V3/V3.11 pipeline or a live accuracy experiment.

| ID | Action | Expected evidence |
|---|---|---|
| OFF-01 | Select Claude Haiku 4.5, persona BK4, sample 0; expand Six recorded probe responses | Six recorded responses, source identity and partition shown as metadata |
| OFF-02 | Expected model Claude Haiku 4.5 → Run offline fingerprinting | No mismatch detected; unconfirmed candidate; zero external target calls |
| OFF-03 | Change expected to Llama 3.1 8B → rerun | Potential mismatch and documentation comparison; no confirmed drift |
| OFF-04 | Open Model cards and inspect identification evidence | Expected/candidate card, available differences and method evidence; mock judge is disclosed |
| OFF-05 | Change trace without rerunning | Stale result not presented as the newly selected trace |
| OFF-06 | Browse repository model cards (offline, read-only) | Reference cards separate from identification |

CLI equivalent: `python -B system/tools/demo_f7.py` (two fixed scenarios, 15 acceptance checks). The demo is useful for presentation and basic integration, not proof of final classifier accuracy.

## 4. Read-only research and registry review

### 4.1 Model and artifact registry (five tabs)

| ID | Tab / action | Expected evidence |
|---|---|---|
| REG-01 | Models and families → inspect inventory and family counts | Canonical IDs, developer/family, provider route, collector status, card counts and declared support |
| REG-02 | Run structural card and collector audit | Structured audit output; incomplete/missing fields disclosed, not invented |
| REG-03 | Reference card identity → select an available model such as Llama 3.1 8B | Compliance, governance, evaluation, risk, source and retrieval information where documented |
| REG-04 | Classifier artifacts → select `random_forest/v3`, `harness/v3`, `lora/v311` in turn → Verify required files and checksums | Required files and hashes pass; each declares the same ten exact identities (below) |
| REG-05 | Datasets | Registered snapshots, usage/counts, split inventory; separate known and held-out cohorts |
| REG-06 | Profiles and releases | Exactly four selectable final review profiles, artifact IDs and probe budget; release history if any, not a guarantee of live activation |
| REG-07 | Add new model | Validation/preview and downloadable configs; see section 9 |

Historical artifacts may also be listed in the registry. Do not interpret their labels as the final selectable methods. In particular older Harness versions include Gemini 3.1 Pro; final Harness V3 does not.

**Final exact identity set (all three final classifiers):** `claude-haiku-4.5`, `claude-sonnet-5.5`, `gemini-3.8-flash`, `gemma3-4b`, `gpt-5.6-luna`, `gpt-5.6-terra`, `llama3.1-8b`, `llama3.2-3b`, `qwen3-8b`, `qwen3.5-9b`.

**Not exact prediction labels:** `claude-haiku-5.5`, `gemma3-1b`, `gpt-6-luna`, `gpt-6.1-terra`, `llama3.2-1b`, `qwen2.5-3b` (six reserved unseen evaluation identities); `gemini-3.1-pro` (registered but outside the final V0 cohort). A catalog entry or available card is not evidence of classifier support. The route `gemini-3.1-pro-preview` is distinct from the canonical ID.

### 4.2 Domain cards and hierarchy

- Inspect the four domain cards: licence/usage and compliance; governance and ongoing review; measured evaluation; risk and evidence quality. Missing or not disclosed fields are not positive assurances. Cards are research documentation, not legal advice or verification of identity.
- `python cards/show_card.py llama3.1-8b` and `python cards/show_card.py --family Llama` demonstrate the exact and family views; `python cards/check_cards.py` checks structural completeness. Card source and retrieval dates can be reviewed directly under `cards/data/` and field definitions under `cards/fields/`.
- Family/developer fallback in live results is conditional on the evidence; it does not identify the individual model. If a live run does not exercise this path, automated `test_fallback_cards.py` covers family, developer, conflicting evidence, exact candidates and mock restrictions. No fallback should be fabricated merely to fill the popup.

### 4.3 Research dashboard (six sections)

UI → **Research dashboard**. Expand the sequential live-review configuration snapshot and verify Stage 1 disabled, RF → Harness → LoRA with thresholds 0.45, 0.85, 0.65. Browse each research section:

| ID | Section | Look for |
|---|---|---|
| RES-01 | Evaluation and models | Known exact accuracy, unseen recall, false rejection, confusion matrices where available; historical vs current experiment distinction |
| RES-02 | Query optimization | Probe selection / budget evaluation, panel results |
| RES-03 | Release comparisons | Threshold evaluation report from `threshold_v311/test_results.json`; selected first-pass row, not the different calibration-selected final gate |
| RES-04 | Dataset provenance | Dataset audit, partition/reference overlap, limitations |
| RES-05 | Diagnostics | Offline diagnostic reports and optional authenticated lookup of an existing live job by ID; no new calls |
| RES-06 | Experiment history | Report sources, artifact/dataset/partition metadata, recorded provenance and limitations |

The team-reported sequential result was 55/60 known correct (91.67%), 17/36 unseen correct (47.22%), 72/96 overall (75%); unseen false acceptance 19/36 (52.78%). It was selected exploratorily after reviewing test results, not independently certified. LoRA training overlap affected 223/360 known replay records, 58/60 panels. Original per-method score caches were not supplied, so exact replay of the reported result is not guaranteed. Scores across methods are not calibrated interchangeable probabilities. See [final integration](system/docs/FINAL_SEQUENTIAL_INTEGRATION.md) and `system/reports/threshold_v311/`. Historical/diagnostic reports are not current worker metrics; mock validation is not accuracy.

## 5. Settings and live identification

**Authorization:** RF requires at most 6 target requests (ordinary answer + five probes); other methods at most 7; Harness and sequential can invoke the external judge if authorized. Four-profile smoke tests total at most 27 target requests and two judge case invocations. These are logical ceilings, not dollar estimates. Each additional live turn is a separate analysis. Avoid confidential inputs, obtain explicit approval, do not automatically retry failures.

UI → **Settings**. Enter token in sidebar. Choose profile, **Provider routing ID**, expected model (comparison only), and actual provider and route. The registered route can be used or overridden. Google, OpenAI, Anthropic and local Ollama are supported target transports, subject to access. For example, if authorized, use expected `gemini-3.8-flash`, Google and route `gemini-3.8-flash`. For keyless local testing use a running Ollama server with an installed model such as `llama3.1:8b`; verify route locally. Cloud credentials are entered in Target API key, not the sidebar. Authorize target costs and, if appropriate, judge transfer/costs. Save chat settings.

| ID | Action | Expected evidence |
|---|---|---|
| SET-01 | Inspect fingerprinting selector and supported/unsupported expected labels | Four profiles only; unsupported identities explicitly marked but remain selectable for open-set experiments |
| SET-02 | Change unsaved settings and navigate away; return and save | Drafts/saved settings behave separately; only Save changes new jobs; settings persist within session |
| SET-03 | Change target or method | Renew authorization before new requests; judge consent required for judge-enabled profiles |
| SET-04 | Try sending without a local token; then enter valid token | Submission blocked without token; valid token allows authorized operation |
| SET-05 | Clear saved settings and credentials, or replace token in a disposable session | Private session data/consent cleared; no automatic deletion of stored jobs |

Use `Explain recursion in two sentences.` as the ordinary prompt for each profile. Open each completed response's **Model cards** and identification evidence. Record operational success independently from candidate correctness.

| ID | Profile (API ID) | Expected execution |
|---|---|---|
| LIVE-01 | Random Forest V3 (`rf_v3`) | Actual RF, five additional probes, no external judge |
| LIVE-02 | Agentic Harness V3 (`harness_v3`) | Six probes, real authorized judge; explicit error/abstention if unavailable |
| LIVE-03 | LoRA V3.11 (`lora_v311`) | Six probes, real local neural inference, no judge |
| LIVE-04 | Sequential (`sequential_v311`) | RF first, later methods only on handoff, shared probe cache, five or six additional probes |
| LIVE-05 | Mismatch: expected Claude Haiku 4.5, actual authorized Gemini Flash route | If candidate differs from expected, potential mismatch plus expected/candidate card differences; expectation unchanged |
| LIVE-06 | Unseen: target an accessible excluded model such as Gemini 3.1 Pro Preview | Desired unseen outcome; false acceptance possible, but an excluded exact label must never be emitted as classifier candidate |

For LIVE-05 turn off **Use registered provider and routing ID** and enter the actual provider/route. For LIVE-06, distinguish provider accessibility from a true unseen test. If unavailable or unauthorized, skip the live test and use the automated boundary checks. A route is not proof of the identity actually served.

### 5.1 Sequential policy and probe independence

| Branch | Expected result |
|---|---|
| RF valid candidate ≥ 0.45 | Select RF; skip Harness/LoRA; five probes |
| RF not accepted; Harness valid candidate ≥ 0.85 | Select Harness; skip LoRA; at most six probes |
| Neither accepted; LoRA valid candidate ≥ 0.65 | Select LoRA; at most six probes |
| Valid final LoRA score below 0.65 | Experimental unseen rejection |
| Final inference unavailable/invalid | Needs review, not an unseen prediction |

Standalone RF and LoRA retain their own thresholds (0.26 and 0.80 respectively). Review actual per-method scores, thresholds/decisions, probe IDs, handoffs/skips and judge mode in the popup or API. Do not try to force a branch by changing the expected identity; expected identity and ordinary chat text are not classifier inputs. The independent fixed probes are LM-01, LM-05, LM-06, I1, I2, V1-15; RF uses the five excluding I1. Each independent probe has no conversational context. The ordinary answer is returned separately. Automated `tests/core/test_sequential_final.py`, `test_stage2_isolation.py` and `test_profiles_registry.py` cover deterministic branches, boundaries, probe isolation and profile validation, avoiding repeated paid calls.

## 6. Chat experience and response controls

Use the same live turns above to minimize cost. Check browser-specific features manually; mocks cannot certify actual rendering or clipboard behavior.

| ID | Action | Expected evidence |
|---|---|---|
| CHAT-01 | Submit a normal question | Ordinary answer appears before fingerprinting completes when timing permits |
| CHAT-02 | Observe progress | Actual running classifier and collecting/identifying phase; fast stages may be missed between polls |
| CHAT-03 | Watch previous replies during polling | Stable transcript and controls; refresh at first answer and terminal result, not full reply redraw every two seconds |
| CHAT-04 | Open Model cards on the current and earlier replies | Independent card snapshots; expected/candidate/fallback cards, comparisons, evidence; no new POST on popup click |
| CHAT-05 | Compare compact statuses | Checking, no mismatch, potential mismatch, unseen, incomplete/insufficient evidence distinct; never verified identity |
| CHAT-06 | Prompt for Markdown headings, bold, list, table, Python code and `$O(n)$` | Native rendered Markdown; raw HTML off; image-embed responses conservatively rendered as text |
| CHAT-07 | Copy response and paste into text editor | Exact raw reply including Markdown, Unicode and line breaks; local clipboard only (browser permissions may block) |
| CHAT-08 | Pause automatic polling → Refresh status → Resume | Job continues independently; no cancellation, duplicate submission or artificial progress |
| CHAT-09 | While running, try Clear conversation or sending another prompt | Disabled during active request |
| CHAT-10 | After completion, Clear conversation | Display and context cleared, saved settings and stored jobs retained |
| CHAT-11 | Inspect an existing job by ID → Retrieve existing job | Authorized old job readable without adding it to conversational context or rerunning inference |
| CHAT-12 | Enable recent chat context; ask “Remember that my imaginary robot is called Atlas.” then “What is my robot called?” | Ordinary answer should have context (model behavior not guaranteed); fingerprinting remains independent. Clear conversation and verify context count is zero |
| CHAT-13 | Change target, expected identity or linked baseline | Fresh connection scope; old context not sent to a different target |

Use `test_final_chat_qol.py`, `test_f7_polish.py`, `test_chat_conversation.py`, `test_settings_persistence.py` for offline evidence, including safe Markdown, image guard, clipboard encoding, status sanitization, snapshot retention and polling decisions.

## 7. Monitored deployments (no provider calls for history alone)

This page stores manually reviewed identity baselines and associated model-card snapshots for an application. It is not a hosting service, scheduler or automatic background monitor. Use a disposable local deployment and clearly mark synthetic review evidence as a demonstration, not a real assertion about a provider.

| ID | Action in Monitored deployments | Expected evidence |
|---|---|---|
| DEP-01 | Register a deployment, label `TA demo - simulated history`, provider Google, route `gemini-3.8-flash` (or authorized alternative) | Owner-scoped deployment ID and route; no provider call; no stored key in deployment metadata |
| DEP-02 | Record a new manually reviewed baseline: select Gemini 3.8 Flash, enter `Synthetic TA review scenario; not real deployment evidence.`, acknowledge manual review | Revision 1; card snapshot and digest; no previous comparison |
| DEP-03 | Append a second simulated revision with another catalog identity, e.g. Llama 3.1 8B, and another explicit synthetic review note | Revision 2; original revision retained; latest reviewed comparison reports identity/family change and available field/source differences |
| DEP-04 | Browse current repository cards and both revision snapshots | Historical snapshots remain separate from current research |
| DEP-05 | Optional authorized live job: use a separate deployment with a legitimately reviewed expected identity (or a clearly simulated baseline); Settings → Owned deployment ID; select it and save | Linked job pins baseline revision; expectation comes from baseline, route from deployment; no automatic baseline update |
| DEP-06 | Open Analysis jobs; copy ID to Chat → Inspect an existing job by ID | Job and pinned revision accessible without resubmission |
| DEP-07 | Review two-owner isolation via section 8 or tests | Other owner cannot read or append history or access jobs |

A manual review acknowledgment is required; a candidate alone is not sufficient. Same-family revision comparisons and cross-family comparisons are both supported. The comparison only covers the two latest reviewed revisions; all earlier revisions remain in history. Use `test_backend_history.py`, `test_backend_deployment_jobs.py`, `test_frontend_deployments.py`.

## 8. Direct API walkthrough

The local FastAPI Swagger UI at <http://127.0.0.1:8000/docs> exposes the actual running request/response schemas. The examples below use PowerShell `Invoke-RestMethod`, in a fourth terminal from the repository root. Equivalent clients (curl, Postman, Python) are fine. Keep credentials out of URLs, saved collections, logs and screenshots. The examples assume the API is running. For endpoints returning expected 4xx errors, inspect the HTTP status in Swagger or PowerShell's error response; these are negative tests, not reasons to automatically retry.

### 8.1 Public, offline and mock routes

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/api/v1/capabilities"
Invoke-RestMethod -Method Post -Uri "$base/api/v1/analyze" -ContentType 'application/json' -Body (@{prompt_text='Explain recursion.'; use_stage1=$false} | ConvertTo-Json)
```

The last route is synchronous **mock** analysis; a mock report must not be interpreted as real model identification. It is distinct from the recorded RF V2 UI demo. To demonstrate durable queueing without provider credentials:

```powershell
$mock = Invoke-RestMethod -Method Post -Uri "$base/api/v1/fingerprint/jobs" -ContentType 'application/json' -Body (@{prompt_text='Explain recursion.'; use_stage1=$false} | ConvertTo-Json)
$mock
Invoke-RestMethod "$base/api/v1/fingerprint/jobs/$($mock.job_id)"
```

Expect HTTP 202, queued state and a job ID, then a status response. Run the separate mock worker once from the same checkout with the same DB configuration:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -B -m system.backend.worker --kind mock --once
```

Poll the same ID again. Expect completed mock result and one attempt, assuming no other mock jobs were queued ahead of it. Do not use a Stage 2 worker to process mock jobs. No target key belongs in this request.

### 8.2 Authenticated read-only routes

```powershell
$token = [System.Net.NetworkCredential]::new('', (Read-Host 'Local development token' -AsSecureString)).Password
$headers = @{Authorization = "Bearer $token"}
Invoke-RestMethod -Uri "$base/api/v1/deployments" -Headers $headers
Invoke-RestMethod -Uri "$base/api/v1/models/llama3.1-8b/card" -Headers $headers
```

Expect owned deployments and the card availability/result. The same route without a bearer token should return 401. An unknown catalog ID should return 404 with valid auth. A registered identity with missing documentation may return `unavailable`, not invented card data.

### 8.3 Live Stage 2 request (optional, authorized and potentially billable)

Start the configured Stage 2 worker first. This example targets Google and uses RF V3. Substitute a route and expectation that are actually authorized for your account; if using local Ollama, use provider `ollama`, an installed model route such as `llama3.1:8b`, the appropriate expected catalog ID, and omit `api_key`. For Harness/Sequential, use the profile IDs from section 5, set `allow_live_judge=$true`, and ensure the worker's external judge is authorized. For LoRA, keep judge consent false and enable the LoRA operator flag.

```powershell
$targetKey = [System.Net.NetworkCredential]::new('', (Read-Host 'Authorized target API key' -AsSecureString)).Password
$body = @{
    mode = 'live_stage2_review'
    provider = 'google'
    target_model = 'gemini-3.8-flash'
    api_key = $targetKey
    prompt_text = 'Explain recursion in two sentences.'
    use_stage1 = $false
    allow_live_judge = $false
    fingerprint_profile = 'rf_v3'
    include_chat_turn = $true
    expected_model_id = 'gemini-3.8-flash'
}
$live = Invoke-RestMethod -Method Post -Uri "$base/api/v1/fingerprint/live-jobs" -Headers $headers -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 8)
$jobId = $live.job_id
Remove-Variable targetKey,body
$live
```

Submit once, then issue this GET as needed until terminal status (no new inference):

```powershell
$job = Invoke-RestMethod -Uri "$base/api/v1/fingerprint/live-jobs/$jobId" -Headers $headers
$job | Select-Object job_id,status,attempt_count,progress_method,progress_phase,error_code,provider_error_category,provider_completion
$job.partial_chat_turn
$job.result.target_queries
$job.result.ui_result | ConvertTo-Json -Depth 20
```

Verify HTTP 202 and a queued ID at submission; owner-authenticated poll returns 200. During execution, `partial_chat_turn` can contain the ordinary answer and `progress_method`/`progress_phase` describe the active classifier. Fast stages can finish between polls. At terminal status, inspect `result.ui_result.method_candidates`, `sequential_decision` (if sequential), `chat_turn`, and `evidence`. `identity_confirmed` and `baseline_auto_updated` remain false; no accepted model ID is promoted. A job may be completed with a review-only candidate, unseen result or incomplete evidence; failure is reported separately. The sanitized provider category and completion fields explain applicable failures. `target_queries` contains the initial UI request plus actual independent probes. Never post your own guessed response or probe array to spoof the result. To see this exact API job in the UI, retrieve the ID in Chat's existing-job expander.

### 8.4 Deployment API (no target calls)

This example creates a **synthetic** history for grading, not an actual verified identity change. It is optional if section 7 has already been demonstrated. No API key is sent to these endpoints.

```powershell
$dep = Invoke-RestMethod -Method Post -Uri "$base/api/v1/deployments" -Headers $headers -ContentType 'application/json' -Body (@{label='TA API synthetic history'; provider='google'; requested_model_id='gemini-3.8-flash'} | ConvertTo-Json)
$id = $dep.id
$dep
Invoke-RestMethod -Uri "$base/api/v1/deployments/$id/changes" -Headers $headers
foreach ($mid in @('gemini-3.8-flash','llama3.1-8b')) {
    $baseline = @{model_id=$mid; acknowledge_manual_review=$true; review_note='Synthetic TA review scenario; not real deployment evidence.'}
    Invoke-RestMethod -Method Post -Uri "$base/api/v1/deployments/$id/baselines" -Headers $headers -ContentType 'application/json' -Body ($baseline | ConvertTo-Json)
}
Invoke-RestMethod -Uri "$base/api/v1/deployments/$id" -Headers $headers
Invoke-RestMethod -Uri "$base/api/v1/deployments/$id/history" -Headers $headers
Invoke-RestMethod -Uri "$base/api/v1/deployments/$id/changes" -Headers $headers
Invoke-RestMethod -Uri "$base/api/v1/deployments/$id/jobs" -Headers $headers
```

Expect create 201, `no_baseline` before the revisions, two appended revisions, and `manual_reviewed_comparison` afterward, including `identity_change: true`, `family_change: true`, and available card differences. The job list is empty until a linked live job is run. For a linked live request, adapt section 8.3 by supplying `deployment_id=$id` **instead of** `target_model` and omitting `expected_model_id`; keep the provider matching the owned deployment and `include_chat_turn=$true`. The backend pins the reviewed baseline and derives the route. This is a billable test if a cloud target is used. A synthetic baseline must remain clearly labeled.

### 8.5 Negative and contract tests (no intentional paid calls)

| ID | Request / test | Expected HTTP or behavior |
|---|---|---|
| API-01 | GET `/health`, `/api/v1/capabilities`, `/openapi.json` | 200; declared capabilities and schemas |
| API-02 | POST `/api/v1/analyze` or `/api/v1/fingerprint/jobs` with a blank prompt or unexpected `api_key` field (dummy value only) | 422, input value not echoed |
| API-03 | POST mock analysis or mock job with `use_stage1:true` | 409; baseline-required / deferred Stage 1 |
| API-04 | GET missing mock job ID | 404 |
| API-05 | Protected live-job, deployment or card endpoint with absent/invalid token | 401 |
| API-06 | Authenticated live-job POST with unsupported `fingerprint_profile`, missing cloud key, or judge consent inconsistent with profile (otherwise valid body) | 422 before queueing/provider call |
| API-07 | Validly shaped live-job POST with `use_stage1:true` | 409; Stage 1 unavailable in this interface |
| API-08 | Linked live-job POST with mismatched provider/route, or with no reviewed baseline and no permitted expectation | 409 for route/provider mismatch; 422 for missing chat baseline |
| API-09 | Append baseline with false/missing acknowledgment or short note | 422; no new revision |
| API-10 | Append baseline with unknown catalog ID | 404; no new revision |
| API-11 | Another authenticated owner's deployment/live-job ID | 404; no leakage of private resource |
| API-12 | POST valid legacy `/api/v1/analyze/live` request with dummy key (default legacy opt-in OFF) | 404; this historical synchronous route is not the recommended live interface |

For API-11, optionally create a second local user (`python -m system.backend.security.setup_dev_auth --user ta-review-other`) and restart the API after provisioning, then use that user's token to GET the original deployment, its history/jobs and the original live job. Expect 404, and its own list should not contain the first user's deployment. Do not run this against someone else's private data. The offline tests already cover these contracts, including owner-scoped access and key redaction. Mock jobs are a distinct local unauthenticated prototype API; do not treat them as private live jobs.

**API source map:** `system/backend/app.py`, `history_api.py`, `schemas.py`, `history_schemas.py`, `jobs/`, `services/stage2.py`, `services/profiles.py`, `security/`. Current Swagger is authoritative for the running schema; some historical saved OpenAPI/docs predate the final profiles. All 16 route/method pairs are covered above (including the intentionally disabled legacy route).

## 9. Developer lifecycle: register, collect, prepare, train, evaluate, publish

These are semi-automated developer workflows, not one-click live retraining. Read-only review and offline automated tests are the recommended marking path. Do actual writes only in a separate scratch checkout with fresh local storage. Do not retrain or publish over final shipped artifacts. The final live profile allowlist stays fixed until a reviewed code/config update.

### 9.1 Model registration and collection

UI → **Model and artifact registry → Add new model**. A harmless preview-only example (fictional local target, never query it):

| Form field | Example |
|---|---|
| Canonical model ID | `ta-demo-model` |
| Display name | `TA Demo Model` |
| Canonical family ID | `ta-demo-family` |
| Family display name | `TA Demo Family` |
| Developer | `TA demonstration` |
| Provider | `ollama` |
| Exact provider routing ID | `ta-demo-model:latest` |
| Access | `open` |
| HTTPS identity documentation URL | `https://example.org/ta-demo-model` (placeholder; not verified documentation) |
| Researcher responsible | `TA demonstration` |
| Allow a new family if needed | Checked |

Click **Validate and preview**. Inspect normalized specification, new family, catalog addition, disabled collector entry, missing card domains, unchanged classifiers and no automatic activation. Preview does not fetch/verify the source or contact a target. Test invalid uppercase/space-containing ID, missing required fields, duplicate provider route or new family without permission: validation should refuse inconsistent metadata. Download both the onboarding specification and single-model collection configuration. The downloadable standalone collection YAML has the selected route enabled, while the shared collector entry would remain disabled upon registration.

If actually testing registration in a scratch checkout, enable the local write flag, acknowledge the exact preview and click **Register reviewed model**. Restart services to reload catalog. Confirm the model is registered with a disabled shared collector route and no new classifier label or generated research card. Repeating an identical CLI registration is idempotent; conflicting metadata is refused. Do not register the fictional demo in the submitted repository. For CLI equivalents, see [model/family onboarding](system/docs/MODEL_FAMILY_ONBOARDING.md):

```powershell
python system/run.py onboard-model status
python system/tools/onboard_model.py plan ta-demo-model.json --allow-new-family
```

The second command assumes the downloaded spec is saved in the current directory. `register`, `draft-cards`, and `publish-cards` are explicit write operations. Cards require actual human research, valid sources and licence mapping; placeholder values are not published facts.

Collector dry-run using the existing mock route (no external requests):

```powershell
python system/collector/collect.py --model mock-model --dry-run --limit 1
```

For a real newly registered model, save the downloaded YAML in `system/collector/`, set authorized provider credentials separately in the collector environment, and preview first. Example uses the demo filename **only for dry-run**:

```powershell
python system/collector/collect.py --models system/collector/ta-demo-model-collection.yaml --model ta-demo-model --prompts system/collector/prompts/fingerprinting_prompts.yaml --prompt-set-version fingerprint_v0 --persona P13 --samples 1 --limit 1 --dry-run
```

To test an actual authorized target, replace all demo values with that real target's downloaded config and specify a new `--out` directory in a scratch checkout. Review prompt set, personas, samples, temperature, max tokens and provider settings first. Removing `--dry-run` sends real prompts; use `--limit 1 --samples 1` and a single persona for a connectivity smoke test only. The collector's transport may differ from the live backend. Raw JSONL records include model/prompt/persona/sample identity, responses and generation metadata, and successful saved samples can be resumed. Errors and blank responses need explicit quality review. Ordinary chat is **not** training data. There is no automatic collection from the Add new model page.

### 9.2 Dataset preparation and provenance

Safe read-only commands from the root:

```powershell
python system/tools/onboard_dataset.py inspect collector_raw/retrain-2026-12-01-known --split-id six_probe_persona_v1
python system/tools/onboard_dataset.py inspect collector_raw/retrain-2026-12-01-unseen --split-id six_probe_persona_v1
python system/tools/onboard_dataset.py validate system/datasets/collector_raw/retrain-2026-12-01-known/raw
```

Inspect manifest/partition counts, provenance and hashes. Dataset validation reports quality/structure, not proof of scientifically independent samples or licence approval. The CLI also supports immutable `register`, grouped `split`, fixed `split-panel`, reference `audit`, and partition `export`. Consult [dataset onboarding](system/docs/DATASET_ONBOARDING.md) for exact commands and quality policy. Registration/split/export writes belong in scratch paths and new version IDs; existing snapshots should not be silently overwritten. `test_dataset_onboarding.py` covers validation, duplicate/version refusal, split integrity, leakage/overlap and export.

### 9.3 Training and classifier onboarding

```powershell
python system/run.py training methods
python system/run.py training history
python system/run.py training plan --config config/training/retrain_open_set_v3.json
python system/tools/onboard_classifier.py --help
```

The plan is for the supplied RF/Harness experiment, not a new training run. It may report already-registered artifacts or other blockers; this is expected for immutable IDs. The orchestrator distinguishes available trainers from deferred/unintegrated methods. RF training uses collected probe panels; Harness builds a reference library; LoRA training uses its own training adapter/configuration and the supplied V3.11 notebook/artifact. Final integration imports the reviewed LoRA bundle, not an automatic retraining of the final three methods. Classifier onboarding exposes candidate template, bundle validation, trusted registration and candidate-config preparation. Inspect [training orchestrator](system/docs/TRAINING_ORCHESTRATOR.md), [classifier onboarding](system/docs/CLASSIFIER_ONBOARDING.md), [LoRA training](system/docs/LORA_TRAINING.md) and [Harness builder](system/docs/HARNESS_REFERENCE_BUILDER.md). `test_training_orchestrator.py`, `test_rf_panel.py`, `test_harness_training.py`, `test_lora_training.py`, `test_classifier_onboarding.py` verify infrastructure on offline fixtures. Do not claim that a mock/tiny fixture training run reproduces final accuracy.

### 9.4 Evaluation, release and rollback

```powershell
python system/run.py release history
python system/tools/release_classifiers.py --help
```

Review `system/docs/RELEASE_WORKFLOW.md`: candidate evaluation, evidence reports, publication with review note/explicit acknowledgments and compatible rollback. Tests (`test_release_workflow.py`, `test_unified_evaluation.py`) exercise refusal of incompatible/unchecked publication, receipt/checksum verification and rollback without automatic activation. The final profiles are explicitly pinned; historical release tools are not an automatic way to replace them. Actual evaluation/training/publication can consume compute or authorized judge calls, and may create files. Use a separate checkout with new IDs if the TA needs to execute those workflows; do not overwrite final reports, bindings or weights. The original exploratory threshold report is retained for review; see section 4.3 and `FINAL_SEQUENTIAL_INTEGRATION.md` for replay limits.

## 10. Robustness and test/source evidence index

Run the full isolated core suite in section 2 for deterministic regression evidence. The table maps features to specific modules to make code review easier; it does not claim that every browser/provider condition is simulated exactly. Most modules use temporary storage or synthetic fixtures.

| Feature / failure mode | Evidence under `tests/core/` | Manual check if needed |
|---|---|---|
| API and mock queue persistence | `test_backend_api.py`, `test_backend_jobs.py` | Queue with worker stopped, process once, retrieve same ID |
| Live jobs, auth and secret handling | `test_backend_live_jobs.py`, `test_backend_deployment_jobs.py`, `test_backend_stage2.py` | Valid/invalid token, second owner, no raw key in responses |
| Provider transports, completion and timeout diagnostics | `test_backend_stage2.py`, `test_backend_openai_live.py`, `test_target_diagnostics.py`, `test_gemini_reasoning_profile.py` | Optional authorized one-request diagnostic; never exhaust quota intentionally |
| Classifier registry and configurations | `test_registry_config.py`, `test_profiles_registry.py`, `test_factory.py` | Artifact checksum and profile preflight |
| RF features and probe budgets | `test_random_forest_adapter.py`, `test_rf_panel.py` | Actual RF inference in live profile |
| Harness reference handling and judge rules | `test_harness_adapter.py`, `test_harness_upstream_rules.py` | Real authorized judge invocation |
| LoRA mapping, rejection and bundle | `test_lora_adapter.py`, `test_lora_v2_bundle.py` | `check_lora_v311.py --smoke` and live LoRA |
| Sequential handoffs, open set, failures | `test_sequential_final.py`, `test_open_set_v3.py`, `test_stage2_isolation.py` | Observe actual selected path, no unnecessary requests |
| Cards and fallback | `test_card_lookup.py`, `test_fallback_cards.py`, `test_backend_history.py` | Inspect card fields, differences and history |
| Conversation, settings, UI and QOL | `test_chat_first.py`, `test_chat_conversation.py`, `test_settings_persistence.py`, `test_final_chat_qol.py`, `test_f7_polish.py`, `test_frontend_f5.py`, `test_frontend_integration.py` | Actual browser behavior, clipboard, flicker, popup layout |
| Research reports and provenance | `test_research_dashboard.py` | Browse all six report sections |
| Registration, datasets, training, release | `test_identity_onboarding.py`, `test_dataset_onboarding.py`, `test_classifier_onboarding.py`, `test_training_orchestrator.py`, `test_release_workflow.py` | Preview, dry-run, plans, inspect stored reports |
| Windows portability and test isolation | `test_repo_root_layout.py`, `test_identity_onboarding.py`, `test_release_workflow.py` | Run core suite on reviewer machine with existing local configuration |

Useful manual failure checks: stop worker while idle, enqueue a **mock** job, restart appropriate worker and inspect persisted state; refresh existing live job without re-POSTing; inspect sanitized provider errors if naturally encountered. If needed and explicitly authorized, use `python -m system.backend.diagnose_target --provider google --model gemini-3.8-flash --allow-request` with an actual accessible route (one real request). Provider credentials, quota, timeouts, token-limit exhaustion and probe errors are covered by regression tests; a failed probe must not erase an existing ordinary reply, and a failed inference must not become a valid unseen prediction. Do not simulate failures by corrupting the submitted weights or deleting the live database.

## 11. Marking record and limitations

Use one row per tested feature ID. Mark **Pass / Fail / Not run** for operational behavior; separately record whether the candidate matches the test's expected known/unseen condition. Record relevant environment, sanitized error category and job ID, profile, target route, expected identity, candidate/unseen/review outcome, number of probes, judge mode and elapsed time if available. Never record actual tokens/API keys. Reuse IDs from the tables rather than making more calls for duplicate evidence.

| Feature ID | Pass / Fail / Not run | Observed behavior / result | Evidence (job ID, screenshot, test output or report path) |
|---|---|---|---|
| OFF-02 | | | |
| REG-04 | | | |
| LIVE-01 | | | |
| LIVE-04 | | | |
| DEP-03 | | | |
| API-06 | | | |
| Other | | | |

**Scope of the submission:** Stage 1 is deferred and remains disabled in live profiles; historical code/tests are retained for research. There is no automatic model-change confirmation, scheduled monitoring, automatic retraining or automatic promotion of baseline revisions. The app is a localhost research prototype with local developer token auth, encrypted job/secret handling and owner scoping, not a production SaaS with public login, rate limits and HTTPS. Provider availability and routing are account-specific. A result of no mismatch does not prove continuity. Unknown/unseen detection remains imperfect. Model-card research may be incomplete or outdated. Final reported research evidence has the provenance limitations in section 4.3. Fresh installation, actual browser behavior, local Windows regression run and real provider/LoRA inference should be independently checked by the reviewer, not inferred from earlier offline results.

**End of review:** stop the three services with Ctrl+C when finished; stop any extra mock worker. Remove local scratch data and test credentials only when no longer needed, without deleting the encryption key for a database you intend to keep. Do not commit `.local`, virtual environments, downloaded base weights or provider credentials. See [final acceptance](system/docs/FINAL_ACCEPTANCE.md) for further setup and security constraints.

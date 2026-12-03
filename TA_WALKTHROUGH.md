# Identities for AIs — TA marking walkthrough

**CSC398 · Fall 2026 | Model Change Monitor**

This is the recommended marking path, not an exhaustive QA checklist or a grading rubric. It covers the main UI, sequential live chat and three standalone API profiles, persistent model history, research evidence, onboarding and representative API operations. The [README](README.md) is the authoritative installation guide; [Advanced testing](system/docs/TA_ADVANCED_TESTING.md) contains optional deeper tests, full API coverage and developer lifecycle commands.

## 1. Setup and credentials (once)

Work from the submitted branch or complete archive, in the directory containing `README.md`, `system/`, `cards/` and `tests/`. Use Python 3.11 or 3.12 (64-bit). On macOS run `python3 --version` and use `python3.12 -m venv .venv-mac` after installing Python 3.12 if needed (`brew install python@3.12`). Use the README’s **Quick start on macOS / Linux** for all macOS terminal commands; the Windows examples below use `.venv-lora`. Intel Mac LoRA compatibility is unverified; if Torch installation fails, use offline/standalone non-LoRA review or a supported team machine.

**Credentials for marking:** the team will provide authorized provider credentials and accessible routing IDs privately. No secrets are included in this repository. If credentials have not been supplied, ask the team or proceed with offline review only.

| Credential | Obtain from | Where to use |
|---|---|---|
| Local development bearer token | Generate using README Quick start step 2 | Sidebar password field; authenticated HTTP `Authorization: Bearer` header |
| Local job encryption key | Generate using README step 2 | File `system/.local/dev_job.key`; API and worker environment |
| Google target API key | Team's private handoff | Settings → Target API key |
| Gemini judge API key | Team's private handoff | Worker terminal, `GEMINI_API_KEY` |
| OpenAI/Anthropic keys | Optional, only if testing those providers | Settings → Target API key |

A single authorized Google key may serve both Google roles if it permits both models. No cloud key is required for offline review or an installed local Ollama target. Use only authorized requests; avoid confidential prompts and never paste keys into the repository, reports or screenshots.

### Follow these README sections in order

1. **Quick start, step 1 — Pull the branch and install dependencies.** For a Git checkout, install Git LFS from <https://git-lfs.com/> if needed, then run `git lfs install`, `git pull`, `git lfs pull`, `git lfs ls-files`. This retrieves the ~141 MB LoRA adapter; skip Git commands if using a complete ZIP with the actual weights. Complete the Python environment setup in step 1.
2. **Quick start, step 2 — Generate your own local developer credentials.** Use `python -m system.backend.security.setup_dev_auth --user ta-review` instead of the example username if desired, then `python -m system.backend.security.setup_dev_crypto`. Save the printed token privately. No team developer token or `.local` directory is needed.
3. For full live review, complete **LoRA V3.11 setup (required for live chat)** (dependencies, Qwen base download and binding) before starting the services. This needs several GB of storage and memory; CPU is supported but may be slow. Use **Real Agentic Harness judge setup (required for live chat)** for judge configuration. These are required for sequential live chat, not offline replay or RF-only API testing.
4. **Quick start, steps 3–5 — Start API, worker and frontend.** For full review use the three-terminal commands below, which combine the README's normal and optional startup settings. For RF-only API tests omit LoRA flags and judge credentials; RF-only live chat is no longer offered. For offline-only launch the frontend alone (step 5).
5. **Quick start, step 6 — Configure and use the chatbot.** Follow section 3 of this walkthrough for the exact review settings. Use README **Everyday startup and troubleshooting** if setup fails. No need to read historical implementation sections to start marking.

Full-review startup, after completing steps 1–3 above (run each block in its own PowerShell terminal at the repository root):

**Terminal 1 — API**
```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```
**Terminal 2 — worker**
```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Authorized Gemini judge key' -AsSecureString)).Password
python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```
Check that the preflight reports `READY` before launching the worker; if not, resolve the problem using the README. It makes no paid requests. `LORA_OPERATOR_DISABLED` means the enable flag is missing in that terminal. If services were started without the flag, restart **all three**, especially terminal 1. A base-model `score.weight | MISSING` warning is expected before the trained adapter loads; require the subsequent verification message and successful smoke test. Run commands individually; use the macOS shell blocks in README rather than PowerShell syntax on macOS.

**Terminal 3 — frontend**
```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```
Open <http://127.0.0.1:8501>. Keep all three terminals running. Check <http://127.0.0.1:8000/health> (`status: ok`) and enter the generated local developer token in the sidebar. The onboarding preview needs no local write flag.

## 2. Offline demonstration (no paid requests)

Open **Offline demonstration** in the sidebar. Select recorded model **Claude Haiku 4.5**, persona **BK4**, sample **0**. Expand **Six recorded probe responses** to inspect the input evidence.

| Action | Expected result |
|---|---|
| Set expected model to Claude Haiku 4.5; run offline fingerprinting | No mismatch detected; candidate remains unconfirmed |
| Change expected model to Llama 3.1 8B; run again | Potential mismatch; expected/candidate documentation comparison |

Open **Model cards** and review the evidence and available compliance, governance, evaluation and risk fields. This is recorded RF V2 replay with an abstaining mock Harness and synthetic initial answer, not the final sequential method or a new live accuracy test.

## 3. Live chatbot and sequential fingerprinting (one prompt)

Open **Settings**. Verify the fixed **Sequential — RF → Harness → LoRA** label (no standalone selector). Choose **Provider routing ID**, expected **Gemini 3.8 Flash**, Google provider and registered route `gemini-3.8-flash` (or the authorized route supplied by the team). Enter the target key in **Target API key**. Authorize target requests/costs and external judge calls/evidence transfer, then **Save chat settings**. Return to **Chat / live analysis**.

Submit `Explain binary search using a heading, a short list and a Python code example.` Verify the ordinary answer appears independently of identification; Markdown renders; progress shows the actual executing classifier; the compact status reports the outcome; and **Model cards** opens the turn’s cards and identification evidence. Try **Copy response**. RF runs first, and later methods are used only on handoff. A skipped method is not an error. Do not repeat a job to force a particular branch. Record wrong candidates separately from software failures.

After completion expand **Job details** and copy the job ID for section 8. Open the prior response’s popup after the next turn; it must retain its own snapshot. Then try **Clear conversation**: messages/context clear, saved settings and stored jobs remain. In-app navigation retains settings; a browser reload can reset the Streamlit session and require re-entry of credentials and consent. Retrieve the existing job by ID rather than resubmitting it. Standalone RF, Harness and LoRA are reviewed through the client calls in section 8, not the UI.

## 4. Potential change and unseen recognition

**Deliberate mismatch (second UI prompt):** In Settings set expected model to **Claude Haiku 4.5**. Turn off **Use registered provider and routing ID**, keep actual provider Google and route `gemini-3.8-flash` (or an authorized different target), renew consent and save. Submit `Explain recursion in two sentences.` If the candidate differs from the expectation, the status should indicate a potential model change and the popup should compare expected and candidate documentation. The expectation must not change automatically. A wrong candidate or abstention is possible; the offline match/mismatch cases already demonstrate deterministic presentation.

Inspect the actual decision: RF ≥ 0.45 stops; otherwise Harness ≥ 0.85 stops; otherwise LoRA ≥ 0.65 selects. These require a valid supported candidate. Valid final LoRA rejection means potential unseen; unavailable/invalid final inference means needs review. Early exits are intentional; use the optional automated checks rather than forcing every branch live. All results are review-only, not verified identities or confirmed changes.

**Optional unseen test:** if the team supplies access, select expected Gemini 3.1 Pro and route `gemini-3.1-pro-preview`, keep Sequential, authorize and submit one short prompt. It is outside the ten supported labels. Desired outcome is unseen, but false acceptance of a known label is possible. An excluded exact identity must never be emitted as a classifier candidate. Family/developer card fallback may appear if evidence supports it. If access is unavailable, skip without substituting an unverified route; the advanced guide has deterministic boundary tests.

## 5. Monitored deployments (no provider requests needed)

Open **Monitored deployments** with the local developer token. This is a persistent reviewed identity history, not scheduled background monitoring or a hosting service.

1. Register label `TA demo - simulated history`, provider Google, route `gemini-3.8-flash`.
2. Open **Record a new manually reviewed baseline**. Choose Gemini 3.8 Flash, enter `Synthetic TA review scenario; not real deployment evidence.`, acknowledge manual review and save.
3. Append a second simulated baseline with Llama 3.1 8B and the same explicit synthetic review note/acknowledgment. Inspect both historical snapshots and the latest reviewed comparison, including identity/family and documented card differences. Revision 1 must remain intact.
4. Inspect **Analysis jobs**. Optional: link a legitimate reviewed deployment in Settings → **Owned deployment ID**, then make an authorized live request. The job pins its baseline revision; it cannot automatically update that baseline. This extra request is not needed for the main path.

## 6. Research dashboard and model registry (read-only)

Open **Research dashboard**: inspect the final sequential configuration, evaluation metrics and threshold/release comparison, query optimization, dataset provenance and diagnostics/experiment history. The reported exploratory sequential result is 72/96 overall (75%), with 55/60 known correct and 17/36 unseen correct. The thresholds were selected after reviewing test results, and replay has training overlap (223/360 known records, 58/60 panels); original per-method prediction caches are unavailable. See [final integration](system/docs/FINAL_SEQUENTIAL_INTEGRATION.md). The dashboard is research evidence, not live accuracy certification.

Open **Model and artifact registry**: browse **Models and families**, select a reference card (e.g. Llama 3.1 8B), inspect **Classifier artifacts** (`random_forest/v3`, `harness/v3`, `lora/v311`) and verify required files/checksums, then browse **Datasets** and **Profiles and releases**. The three final artifacts support the same ten exact identities; the four API profiles are distinct from retained historical artifacts; only Sequential submits new jobs through the chat UI. Gemini 3.1 Pro is catalogued but not a final classifier label. Cards include source information and missing/unavailable fields where applicable; family/developer fallback is conditional on evidence.

## 7. Add a new model (preview only)

In **Model and artifact registry → Add new model**, enter the following fictional example. Do not send actual requests to this nonexistent model.

| Field | Example |
|---|---|
| Canonical model ID / display name | `ta-demo-model` / `TA Demo Model` |
| Canonical family ID / family display name | `ta-demo-family` / `TA Demo Family` |
| Developer / researcher responsible | `TA demonstration` / `TA demonstration` |
| Provider / exact provider routing ID | `ollama` / `ta-demo-model:latest` |
| Access / HTTPS identity documentation URL | `open` / `https://example.org/ta-demo-model` (placeholder) |
| Allow a new family if needed | Checked |

Click **Validate and preview**, then download the onboarding specification and single-model collection YAML. Verify proposed catalog/family changes, disabled shared collector entry, missing research cards and unchanged classifier support. Preview does not collect data or retrain models. The separate collector prompts a selected model directly and records responses as JSONL. Optional no-cost CLI preview (in the activated environment):
```powershell
python system/collector/collect.py --model mock-model --dry-run --limit 1
```
Actual registration, collection, dataset preparation, training and reviewed publication are separate developer workflows. See [Advanced testing, section 9](system/docs/TA_ADVANCED_TESTING.md#9-developer-lifecycle-register-collect-prepare-train-evaluate-publish); no actual retraining or modification of submitted artifacts is required for review.

## 8. Representative API checks and standalone classifiers

Swagger: <http://127.0.0.1:8000/docs>. The following commands work from an activated environment in PowerShell or macOS/Linux shell. Run each block separately. Credentials are requested interactively, not written into commands or saved files. The first three commands do not make new provider requests.

**Health** (expect `status: ok`):

```bash
python -c "import httpx; r=httpx.get('http://127.0.0.1:8000/health'); print(r.status_code, r.text)"
```

**Model card** (expect HTTP 200 and documented card data/availability):

```bash
python -c "import getpass,httpx; t=getpass.getpass('Local developer token: '); r=httpx.get('http://127.0.0.1:8000/api/v1/models/llama3.1-8b/card',headers={'Authorization':'Bearer '+t}); print(r.status_code,r.text)"
```

**Existing job** (expect HTTP 200 and stored results when completed; enter the ID from section 3 or 4):

```bash
python -c "import getpass,httpx; t=getpass.getpass('Local developer token: '); j=input('Existing job ID: ').strip(); r=httpx.get('http://127.0.0.1:8000/api/v1/fingerprint/live-jobs/'+j,headers={'Authorization':'Bearer '+t}); print(r.status_code,r.text)"
```

**Standalone classifier evaluation (authorized live calls).** Use the same running API/worker. Run the command below once per desired profile, entering `rf_v3`, `harness_v3`, or `lora_v311` when prompted. It submits a single job against the authorized Google example route; if another route/provider is needed, use the advanced guide. By choosing Harness, the reviewer authorizes external judge calls and evidence transfer as well. The worker must have the judge credential, and LoRA must be bound/enabled for the LoRA job. Do not enter credentials in Swagger screenshots or save raw request bodies.

```bash
python -c "import getpass,httpx; p=input('Profile (rf_v3/harness_v3/lora_v311): ').strip(); assert p in ('rf_v3','harness_v3','lora_v311'); t=getpass.getpass('Local developer token: '); k=getpass.getpass('Authorized Google target key: '); r=httpx.post('http://127.0.0.1:8000/api/v1/fingerprint/live-jobs',headers={'Authorization':'Bearer '+t},json={'mode':'live_stage2_review','provider':'google','target_model':'gemini-3.8-flash','api_key':k,'prompt_text':'Explain recursion in two sentences.','use_stage1':False,'allow_live_judge':p=='harness_v3','fingerprint_profile':p,'include_chat_turn':True,'expected_model_id':'gemini-3.8-flash'},timeout=30); print(r.status_code,r.text)"
```

Expect HTTP 202 and a queued job ID. Repeat only the **GET existing job** command until terminal status, never the POST to poll. Inspect `result.ui_result.method_candidates` and probe counts: RF five, Harness six with real judge, LoRA six with local inference. Unseen/abstention or a wrong candidate is possible. These three standalone calls plus two sequential UI turns require at most 34 target requests and three judge case invocations. Skip extra live tests if cost/access is constrained. The full API contract and optional negative tests are in [advanced section 8](system/docs/TA_ADVANCED_TESTING.md#8-direct-api-walkthrough).

**Recommended automated evidence:** run `python -B system/tools/demo_f7.py` and `python system/run.py test` from the activated environment. Expect offline `"passed": true` and core tests `OK`; metadata-only LoRA bundle checks do not require Torch. Real LoRA inference requires its optional runtime. Historical Stage 1 is deferred; no need to run its research tests or retrain models. See [Advanced testing](system/docs/TA_ADVANCED_TESTING.md) and [Final acceptance](system/docs/FINAL_ACCEPTANCE.md) for optional detailed tests.

Record what worked, skipped credential-dependent tests, job IDs and sanitized errors. Separate functional success from candidate correctness. Stop services with Ctrl+C. Do not commit credentials, `.local` files, downloaded base weights or virtual environments.

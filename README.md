# Identities for AIs (CSC398, Fall 2026)

Which AI model is really behind a chatbot, and has it changed?

Companies deploy chatbots built on models like Llama, Gemini, Claude or GPT, and the model name on the website is not proof of what is running. Vendors can swap or update a model without telling anyone, and the same name can behave differently months later. Our system identifies the model from a few fixed questions, says "Unknown" when it does not recognize it, flags evidence of a potential change in a registered chatbot's model, and attaches a model card (compliance, governance, evaluation or risk) to the result.

## How it works — final identification pipeline

The system fingerprints a target using five or six independent, fixed probes. The normal chatbot response and conversation history are not classifier inputs. Results are candidate identities, not confirmed attribution or confirmed drift; the expected model is never updated automatically.

The live chat UI uses **Sequential — RF → Harness → LoRA** exclusively. The authenticated live-job API retains all four profiles for individual classifier evaluation:

| Profile | Method | Additional target probes | Requirements |
|---|---|---:|---|
| Sequential — RF → Harness → LoRA | RF V3 (0.45), Harness V3 (0.85), LoRA V3.11 (0.65) | 5–6 | Real judge and bound local LoRA |
| Random Forest V3 | Greedy selected probes, statistical text features | 5 | Basic CPU environment |
| Agentic Harness V3 | Reference-based external Gemini judge | 6 | Judge credential and explicit consent |
| LoRA V3.11 | Fine-tuned Qwen sequence classifier, mean probe probabilities | 6 | Local base weights and adapter runtime |

Sequential identification is the only live combined policy. The first valid known candidate at or above its stage threshold ends the sequence. Otherwise the next method runs, reusing shared probe responses. A valid final score below 0.65 produces `unseen`; missing or failed final evidence produces `needs review`. Standalone rejection rules remain unchanged (RF V3 0.26, LoRA V3.11 0.80, Harness original rules). The scores are method-specific, not calibrated probabilities of correctness. The judge output allowance is 4,096 tokens.

Joshua's saved first-pass exploratory comparison reports 55/60 known correct, 17/36 unseen detected and 72/96 overall (75.00%). It was chosen after comparing test results; it is not the report's separate calibration-selected configuration or an independent holdout. The original per-method prediction caches are not shipped. See [final integration and limitations](system/docs/FINAL_SEQUENTIAL_INTEGRATION.md).

**Model cards.** The group's exact-version, family and developer card fallback is retained, using supported evidence rather than treating an unseen card as a trained label. Registered deployments support reviewed history and potential change comparisons.

## The three methods and what we measured

The final live methods use only independent probe responses. The earlier experiments below are retained from the team's previous README for context; they used different versions, cohorts and evaluation protocols, so the numbers are not directly comparable or estimates of final live accuracy.

| Method | How it works | Reported experimental results | Main limitations |
|---|---|---|---|
| **Agentic Harness** | A Gemini judge compares responses against reference profiles. Code rules check the judge's proposed identity, including sibling phrases, a self-similarity floor, cutoff dates and insufficient evidence. Adding a supported identity requires a rebuilt, reviewed reference artifact rather than neural retraining. | Earlier standalone tests: 23/24 unseen models returned Unknown, 97% of swapped models were flagged as drift, and approximately 81% of known versions were identified exactly. These are historical results, not final Harness V3 performance. | Requires an authorized external judge and consent to transfer probe evidence; subject to provider quota limits. |
| **LoRA classifier** | A Qwen model fine-tuned with LoRA classifies probe answers; the final system uses the ten-class V3.11 adapter. | Earlier five-class notebook: 67.6% exact model and 89.4% family accuracy (TF-IDF baseline 63.1% and 81.9%; random guessing 20% for five exact labels). These figures predate V3.11. | Limited training data; requires compatible local runtime and Qwen base weights. |
| **Random Forest** | Adapted from LLMmap, using selected probes and statistical text features, including hashed n-grams. | RF V2 closed-set test (17 labels): 94/102 exact (92.2%) and 101/102 at family level. RF V3 open-set test: 51/60 known correct and 14/36 unseen rejected (38.9%). | Unseen rejection remains weak; closely related versions are difficult to separate. |
| **Sequential (all three)** | Stops at the first valid known candidate meeting its method's threshold, reusing independent probe responses. | Exploratory comparison: 55/60 known correct, 17/36 unseen detected, 72/96 overall (75.0%). | Test-selected thresholds, training overlap in the replay cohort, method-specific scores that are not calibrated probabilities. |

For the final configuration, reported provenance and reproducibility limitations, see [final integration and limitations](system/docs/FINAL_SEQUENTIAL_INTEGRATION.md) and the Research dashboard. The earlier standalone Harness and LoRA figures are historical team-reported results, not independently revalidated here.

## Model cards

The card library documents the implications of a model for organizations such as banks across four domains. In the chatbot, expected and candidate cards and available comparisons are accessible from each response's **Model cards** popup. Cards can also be inspected separately in the registry.

| Domain | What it covers |
|---|---|
| Compliance | Licence and usage rules |
| Governance | How the model is approved and kept under review |
| Evaluation | What has been measured about it |
| Risk | Known risks, including accuracy, data leakage and misuse |

**Coverage:** the original library contains 17 individual model identities with four domain cards each (68 individual-model domain cards). This is documentation coverage, not classifier coverage: all three final classifiers support the same ten exact identities. The other seven documented identities are outside their exact prediction labels.

| Family | Supported exact identities | Other documented identities (not exact classifier labels) |
|---|---|---|
| Claude | Haiku 4.5, Sonnet 5.5 | Haiku 5.5 |
| Gemini | 3.8 Flash | 3.1 Pro |
| Gemma | 3 4B | 3 1B |
| GPT | 5.6 Luna, 5.6 Terra | 6 Luna, 6.1 Terra |
| Llama | 3.1 8B, 3.2 3B | 3.2 1B |
| Qwen | 3 8B, 3.5 9B | 2.5 3B |

The six excluded identities other than Gemini 3.1 Pro are reserved unseen evaluation identities. Gemini 3.1 Pro is catalogued but outside the final V0 evaluation cohort. Family/developer documentation is not an extra exact classifier label.

How the cards work:

- Research fields record source links and retrieval dates where available. Missing or undisclosed information is not guessed.
- Field definitions distinguish research, licence-library (`system/collector/licences.yaml`), organization-supplied and runtime-generated information.
- When supported by the identification evidence, card lookup can fall back from exact version to family (requiring at least two known versions), to developer, or to no card. Group-level information is not confirmation of the deployed model's identity or obligations.
- Individual cards are under `cards/data/<domain>/<model>.yaml`, with field definitions in `cards/fields/`.
- `python cards/new_model.py` provides blank-card creation tooling; `python cards/check_cards.py` checks card structure, and `python cards/show_card.py llama3.1-8b` displays a model's cards.

The cards are research drafts from public sources, not legal or compliance assurances. They require human review before operational use. Monitored deployments retain manually reviewed identity baselines and their card snapshots; fingerprinting can flag a potential mismatch, but cannot automatically confirm a change or replace a baseline.

## Current prototype

Sequential is fixed for new chat submissions. Standalone RF, Harness and LoRA remain available through authenticated client calls; the registry lists all four API profiles. Historical configurations and the credential-free recorded RF V2 demonstration remain research-only. Stage 1 is deferred. No new management pages are introduced.

## TA marking guide

Start with [TA_WALKTHROUGH.md](TA_WALKTHROUGH.md) for the recommended review sequence, exact UI inputs, representative API commands and expected results. This README is the installation and troubleshooting reference. The [optional advanced testing guide](system/docs/TA_ADVANCED_TESTING.md) provides comprehensive API, developer lifecycle, and regression/source evidence; there is no need to perform every test or retrain any model for marking.

For **live chat review**, complete Quick start steps 1–2 and the LoRA setup section before starting all three services in steps 3–5. Configure the real judge in terminal 2. Standalone tests use the client calls in the walkthrough; no profile selector is provided in chat. Step 6 explains the basic chat setup; the walkthrough specifies the review scenarios. The team provides authorized provider keys and accessible routing IDs privately; reviewers generate their own local developer token and encryption key. No credentials are stored in these instructions. For an offline-only review, use the short route below.

## Reviewer quick start (no credentials or GPU)

For the fastest evaluation, use the recorded offline demonstration. It runs an actual RF V2 classifier on recorded probes, with a mock Harness that abstains. It is **not** the new three-method sequence or a new live experiment.

1. Obtain the full project checkout/archive and follow **Quick start, step 1** below to install the basic dependencies. If using a Git checkout, complete the Git LFS commands in step 1 before checking artifacts.
2. Run only `python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false` from the active environment at the repository root.
3. Open <http://127.0.0.1:8501>, choose **Offline demonstration**, and select the recorded Claude Haiku 4.5 / BK4 / sample 0 trace.
4. Run once with Claude Haiku 4.5 as the expected model (match) and once with Llama 3.1 8B (potential mismatch). Inspect the candidate evidence and model cards.

For real live chat, follow all six live startup steps below, including the LoRA setup section and judge configuration. For offline-only review, do not download the Qwen base or configure provider keys. See the [final acceptance checklist and reviewer access plan](system/docs/FINAL_ACCEPTANCE.md) for the four-profile test matrix and deployment boundaries.

## Repository layout

- `system/`: collector, runtime/backend, canonical catalog, raw snapshots/splits, versioned artifacts, training and release tools, documentation and reports. The Agentic Harness reference code is bundled with each versioned Harness artifact under `system/models/harness/`.
- `tests/`: core tests, deferred research tests, and retained evaluation fixtures.
- `cards/`: authoritative model-card library, field schemas and existing research. The collector configuration and licence library now live in `system/collector/`.

## Quick start — run the UI from a fresh checkout (Windows PowerShell)

Run these commands from the **repository root** (the folder containing this README, `system/`, `cards/`, and `tests/`). Use three terminals in the same checkout. Python **3.11 or 3.12 (64-bit)** is recommended for the live dependencies. The credential-free offline demonstration and RF-only API client tests require no Qwen base download or GPU. Full live chat requires the local LoRA runtime and judge setup.

### 1. Pull the branch and install dependencies (once)

After cloning the repository and switching to the submitted branch, open PowerShell in the repository root. The trained LoRA V3.11 adapter (`system/models/lora/v311/adapter_model.safetensors`, approximately 141 MB) exceeds GitHub's standard file-size limit and is distributed through Git LFS for Git checkouts. Install [Git LFS](https://git-lfs.com/) if needed and run:

```powershell
git lfs install
git pull
git lfs pull
git lfs ls-files
```

Confirm that the adapter appears in the LFS listing and that the local file is the actual large weights file, not a tiny text pointer. If you extracted a complete ZIP containing the actual weights, skip all four Git commands. After installing the Python dependencies below, run `python -B system/tools/check_lora_v311.py` to check the adapter's integrity. The separate Qwen base download is required for live chat and standalone LoRA inference; see the LoRA setup section. Metadata-only checkpoint inspection and the core offline suite do not require Torch.

```powershell
python --version
python -m venv .venv-lora
.\.venv-lora\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r system/requirements-integrated.txt -r system/requirements-backend.txt -r system/frontend/demo_ui/requirements.txt
python -m pip check
```

If `python` selects the wrong interpreter, use `py -3.12 -m venv .venv-lora` (with Python 3.12 installed) instead of the creation command. If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and retry, or replace `python` with `.\.venv-lora\Scripts\python.exe` in every command. Reuse an existing compatible environment if you already have one; do not recreate it on every launch. Do **not** install the legacy `requirements-stage1.txt` into this environment (its scikit-learn version differs from live RF).

### 2. Generate your own local developer credentials (once)

With the environment active, run:

```powershell
python -m system.backend.security.setup_dev_auth --user developer
python -m system.backend.security.setup_dev_crypto
```

Copy the **development token** printed by the first command and save it privately. It is shown only once. The second command creates the local encryption key file `system/.local/dev_job.key`; it preserves an existing key. These commands require no provider account or payment.

| Credential | Purpose | Where it goes |
|---|---|---|
| Local development bearer token | Authenticates to your own local backend | Sidebar password field in the UI |
| `system/.local/dev_job.key` | Encrypts local queued jobs and credentials | Loaded into `SYSTEM_JOB_FERNET_KEY` in API and worker terminals |
| Target provider API key | Authorizes requests to the target model | Settings → Target API key |
| `GEMINI_API_KEY` (required for live chat) | Authorizes the separate Harness judge | Worker terminal only |

**Can teammates use my developer token?** Not on a fresh checkout: the backend accepts only tokens whose hashes are registered in its own `system/.local/dev_users.json`. That file and the encryption key are ignored by Git. Each teammate should generate their own token and encryption key. A token would work on another backend only if that backend has the matching registration; do not share credentials or copy another person's `.local` directory. Rerunning the auth command with the same username rotates its token; restart the API afterward. Never delete or replace an encryption key while keeping its existing encrypted database. Do not commit keys, token files, or local databases.

### 3. Start the API (terminal 1)

For live chat, first complete **LoRA V3.11 setup (required for live chat)** below, then start the services. Set the enable flag in every service terminal, including the API. Environment variables do not propagate to services already running. Restart all three after enabling LoRA.

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Leave this terminal running. Open <http://127.0.0.1:8000/health> and confirm `status: ok`. Open <http://127.0.0.1:8000/api/v1/capabilities> and confirm `live_jobs_available: true` and `stage2_review_jobs_supported: true`. This checks API configuration, not worker liveness. If either service fails, do not submit a paid request.

### 4. Start the Stage 2 worker (terminal 2)

Open a new PowerShell terminal at the repository root:

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Authorized Gemini judge API key" -AsSecureString)).Password
python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

Run the preflight first and proceed only when it reports `READY`. Leave the worker running. A quiet terminal while no jobs are queued is normal. The API and worker must share the same encryption key and database (default `system/.local/jobs.sqlite3`). Do not start multiple workers for this quick start. The configured worker supports all four API profiles; the chat always submits `sequential_v311`. For standalone RF-only client testing without the judge or LoRA runtime, omit the LoRA flags and judge setup/consent and use the RF profile through the API, not the chat.

### 5. Start the frontend (terminal 3)

Open a third PowerShell terminal at the repository root:

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open **<http://127.0.0.1:8501>** in your browser. Keep all three services local; this is not a production deployment.

### 6. Configure and use the chatbot

1. Paste your generated **Local development bearer token** into the sidebar password field (not a provider API key).
2. Open **Settings** in the sidebar.
3. Under **Fingerprinting**, verify the fixed **Sequential — RF → Harness → LoRA** label. There is no live-chat method selector; standalone evaluation uses the API.
4. Under **Target connection**, choose **Provider routing ID**, select the **Expected underlying model**, and use its registered route if valid for your account. Otherwise, choose your actual target provider and enter the exact available provider routing ID. The expectation is a comparison baseline, not a verified target identity.
5. For a cloud target (OpenAI, Anthropic or Google), enter your own authorized **Target API key**. A developer token is not a substitute for it.
6. Check **I authorize the target requests and associated costs**. Optionally enable recent chat context. Also authorize external judge calls and transfer of probe responses/reference examples. The judge may incur costs; consent is required even if RF exits early.
7. Click **Save chat settings** and return to **Chat / live analysis**.
8. Submit a short non-confidential message, e.g. `Explain recursion in two sentences.` The original response appears independently of fingerprinting. Click **Model cards** beneath any reply to open that turn’s expected and candidate cards, differences and available diagnostic evidence. Close the popup to continue chatting. Earlier replies retain their own card snapshots. Assistant replies render native Markdown (headings, lists, code, tables, and dollar-delimited math) with raw HTML disabled. Replies containing a Markdown image opener are conservatively displayed as plain text to avoid remote image loads. User prompts, card fields, and probe evidence remain plain text. The **Copy response** control copies the exact original answer, including its Markdown source, to your browser clipboard; if clipboard access is blocked, select the reply text manually.

**During fingerprinting:** only the small progress area polls automatically (every two seconds). It reports the worker's actual current classifier and whether probes are being collected or evidence is being analyzed. Fast stages can finish between polls. The reply and card popovers remain outside the polling fragment, with a full transcript refresh when the original answer first arrives or the job finishes. **Clear conversation** resets displayed turns and context, not saved settings or encrypted job history; it is disabled while a job is active. Provider failures show safe corrective guidance rather than raw provider messages. No automatic retry or resubmission is performed.

If updating from an earlier version, stop and restart **all three services** using the above commands. The backend adds nullable progress and sanitized provider-error columns to the existing SQLite table automatically; no database deletion or credential regeneration is needed. No new dependencies are required. Actual browser rendering, clipboard permissions and real live requests still need local acceptance testing.

RF uses up to one ordinary target request plus five independent probes; six-probe profiles use up to seven target requests, excluding any external judge calls. Cloud requests may incur charges. Settings persist during in-app navigation, but reloading the browser tab (including reconnecting to a new Streamlit session) may clear them. Re-enter the developer token, target key and consent if needed. Job history remains on the backend; retrieve an existing job by ID rather than resubmitting it. Secrets and consent are not persisted in browser storage. Changes to the target or classifier require renewed authorization. All candidates, including `unseen`, remain experimental or review-only.

For this first live test, use a cloud target you are authorized to access or a locally running Ollama model with its exact routing ID. Ollama does not require a target API key.

### Optional: try the UI without any API keys

After step 1, run only the frontend command in step 5 and select **Offline demonstration**. No token, provider key, backend or worker is necessary. Choose the recorded Claude Haiku 4.5 / BK4 / sample 0 trace; use Claude Haiku 4.5 as the expectation for a match or Llama 3.1 8B for a simulated mismatch. This replays recorded probes using RF V2 and an abstaining mock Harness judge. It is not a live identification or new accuracy experiment.

You can also run the offline acceptance check:

```powershell
python -B system/tools/demo_f7.py
```

### Real Agentic Harness judge setup (required for live chat)

Use your own authorized Gemini judge key (separate from the target key). Stop the worker with Ctrl+C. In terminal 2, keeping the same environment and Fernet key, enter the judge key privately and restart:

```powershell
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Gemini judge API key" -AsSecureString)).Password
python -B system/tools/check_live_profiles.py --profile harness_v3 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

The full live-chat startup in steps 3–5 already includes the judge settings. In Settings authorize external judge calls/transfer of probe responses and reference examples, then save. Standalone Harness uses `fingerprint_profile: "harness_v3"` in the authenticated API with `allow_live_judge: true`. A mock judge deliberately abstains; it does not provide real identification. The full three-method profile requires real Harness consent. Additional judge costs may apply. Do not use confidential data.

### LoRA V3.11 setup (required for live chat)

The adapter is in the branch; the Qwen base model is not. Skip this section only for offline replay or standalone non-LoRA API testing. The local model requires several GB of storage and substantial memory (GPU optional). Stop all three services before setup. In the active environment:

```powershell
python -m pip install -r system/requirements-lora-v311.txt
python -m pip check
python -B system/tools/check_lora_v311.py
```

The notebook does not pin the training commit. To reproduce Joshua’s experiment, download its recorded reconstructed base revision below; this is not proof that the original training revision was identical:

```powershell
$revision = '8faed761d45a263340a0528343f099c05c9a4323'
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-1.5B', revision='$revision', allow_patterns=['*.json','*.safetensors','*.txt'])"
python -B system/tools/check_lora_v311.py --base-revision $revision --bind
```

If the artifact is already bound locally, use `python -B system/tools/check_lora_v311.py --smoke` instead. `bound: true` means a revision is pinned in the manifest; `inference_tested: true` means this invocation also performed a local inference check. A bare bundle check on an unbound checkout legitimately reports `bound: false`. Proceed only after real inference passes. Transformers may report `score.weight | MISSING` when loading the base model. The trained adapter supplies that head; the runtime explicitly compares every loaded adapter tensor against the checkpoint and prints confirmation only after verification succeeds. Do not suppress unexpected warnings or retrain to remove this expected one. An unauthenticated Hugging Face download warning is not a failure if the download completes; an authorized HF token is optional for improved limits. Binding modifies local artifact metadata; do not commit a different base revision as a team release without review.

In **each of the three service terminals**, before restarting the commands in steps 3–5:

```powershell
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
```

Check the desired profile before using it. Set the LoRA flag in the terminal running these checks as well; it is not inherited from another PowerShell window. `LORA_OPERATOR_DISABLED` means the flag is missing, not a failed artifact checksum.

```powershell
python -B system/tools/check_live_profiles.py --profile lora_v311
# Only for a configured real judge:
python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge
```

Then use the fixed **Sequential — RF → Harness → LoRA** in Settings. It requires real Harness worker setup and judge consent as above; it may stop after RF without invoking the judge or loading LoRA. Standalone LoRA remains an API client profile. Run the sequential preflight first to verify all three methods. See [LoRA setup](system/docs/LORA_V311.md) and [final integration](system/docs/FINAL_SEQUENTIAL_INTEGRATION.md).

### Everyday startup and troubleshooting

After the first setup, simply repeat steps 3–6 (including the required LoRA and judge environment settings for live chat) in three terminals. No dependency reinstall, token regeneration or base model download is needed unless the environment changes. Stop services with Ctrl+C before pulling updates, and preserve your `.local` directory and locally bound LoRA manifest.

| Problem | Check |
|---|---|
| `401` / invalid bearer token | Use your locally generated developer token; restart API after rotation. |
| `503` / live jobs unavailable | Generate local credentials; ensure the API loaded the encryption key. |
| Job remains queued | Confirm the Stage 2 worker is running from the same checkout, with the same DB and key. |
| Classifier profile unavailable | Run `python -B system/tools/check_live_profiles.py --profile rf_v3` (substitute the desired profile ID); restart all services. |
| Harness judge unavailable | Worker requires `--allow-live-judge`, judge credential and frontend consent. |
| LoRA or sequential profile fails to load | Complete binding and set `SYSTEM_ENABLE_EXPERIMENTAL_LORA` in all three terminals; run the corresponding profile preflight. Sequential chat may be visible before its dependencies are ready. If the API was launched before setting the flag, stop and restart it with the flag too. |
| Provider request fails | Check provider key, routing ID, permissions and quota. Do not automatically resubmit a potentially billable job. |

Optional automated checks (no provider calls):

```powershell
$env:PYTHONPATH = "system;."
python -B -m unittest tests.core.test_sequential_final tests.core.test_profiles_registry tests.core.test_settings_persistence -v
```

For the full core suite, use `python system/run.py test`; `--research` runs the historical Stage 1 checks and `--all` runs both. The launcher isolates offline tests from live API credentials, auth files, SQLite storage and operator flags in the invoking terminal. Prefer this launcher over direct `unittest` discovery on a configured checkout. Real provider availability, Windows/browser behavior and actual LoRA inference should be verified locally.

## Quick start on macOS / Linux

Same steps as above, with bash/zsh commands. Check `python3 --version` first; the system Python may be 3.9. Use Python 3.11 or 3.12 (64-bit); Python 3.12 is recommended on macOS. On macOS with Homebrew, if necessary run `brew install python@3.12`, then use `python3.12 --version`. Apple Silicon was tested by a team member; Intel macOS full LoRA is unverified and compatible Torch wheels may be unavailable for the chosen versions. If the LoRA dependency installation or smoke test fails on Intel, use offline replay/standalone RF or Harness API tests, or a supported team machine for the full sequential review. For Git checkouts run the same four Git LFS/pull commands from step 1 before checking artifacts. Use `python -m pip` so packages go into the active environment.

```bash
python3 --version
python3.12 -m venv .venv-mac
source .venv-mac/bin/activate
python -m pip install -r system/requirements-integrated.txt -r system/requirements-backend.txt -r system/frontend/demo_ui/requirements.txt
python -B system/tools/demo_f7.py        # offline check, should end with "passed": true
```

Credentials (once): `python -m system.backend.security.setup_dev_auth --user developer` and `python -m system.backend.security.setup_dev_crypto`.

Use the same environment name in every terminal. On Linux, use an available Python 3.11/3.12 interpreter to create the environment. For live chat, install and bind LoRA from the activated environment before launching the services (skip for offline-only or standalone non-LoRA API tests):

```bash
python -m pip install -r system/requirements-lora-v311.txt
python -m pip check
revision=8faed761d45a263340a0528343f099c05c9a4323
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-1.5B', revision='$revision', allow_patterns=['*.json','*.safetensors','*.txt'])"
python -B system/tools/check_lora_v311.py --base-revision "$revision" --bind
```

For an already bound checkout run `python -B system/tools/check_lora_v311.py --smoke` instead of downloading/binding. Start the three services from the same checkout, one terminal per block. Run the commands one at a time; stop if preflight fails.

**Terminal 1 — API**

```bash
source .venv-mac/bin/activate
export SYSTEM_ENABLE_EXPERIMENTAL_LORA=1
export SYSTEM_JOB_FERNET_KEY="$(cat system/.local/dev_job.key)"
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — worker**

```bash
source .venv-mac/bin/activate
export SYSTEM_ENABLE_EXPERIMENTAL_LORA=1
export SYSTEM_JOB_FERNET_KEY="$(cat system/.local/dev_job.key)"
export GEMINI_API_KEY="$(python -c 'import getpass; print(getpass.getpass("Authorized Gemini judge API key: "))')"
python -B system/tools/check_live_profiles.py --profile sequential_v311 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

**Terminal 3 — frontend**

```bash
source .venv-mac/bin/activate
export SYSTEM_ENABLE_EXPERIMENTAL_LORA=1
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

For offline-only review, start only the frontend (no flag needed). For standalone RF-only API tests, the API and worker can start without the LoRA flag or judge credentials/consent. For full live chat, all three services must be restarted after enabling LoRA, including terminal 1. Use the same Settings workflow in step 6 and the cross-platform API examples in the TA walkthrough. The optional standalone local Ollama target has no target key, but sequential chat still requires authorized judge access.

## Add a new model

1. Register the model and collect its answers. Registration alone does not enable recognition: Harness needs a rebuilt, reviewed reference artifact; RF and LoRA need retraining to include a new individual identity.
2. Write its model cards (one per domain) from the model's official documentation, and run `cards/check_cards.py`.
3. Rerun the tests. More models change how the sibling and floor checks behave, so earlier results can shift.
4. LoRA and the random forest only learn the new model after retraining, and a person reviews each new candidate before it goes live.

Registering a model adds catalog metadata, not a classifier label. An unsupported target may be rejected as unseen or incorrectly matched to a supported label; exact predictions are limited to the trained identities. Family/developer fallback is conditional on evidence. See the walkthrough for a safe onboarding preview; actual data collection is a separate CLI operation.

## Developer commands

`python system/run.py` exposes `config`, `example`, `evaluate`, `test`, `onboard-model`, `onboard-dataset`, `onboard-classifier`, `training`, and `release`. Except for tests, relative CLI paths remain relative to `system/`. Standalone collector/tools invoked directly resolve their explicit paths according to their own CLI; use repository-root paths in the commands below.

```powershell
python system/collector/collect.py --model mock-model --dry-run --limit 1
python system/run.py onboard-model status
python system/run.py training methods
python cards/show_card.py --family Llama
python system/run.py release history
```

## Guides

- [Repository migration and path changes](system/docs/REPOSITORY_CONSOLIDATION.md) — read before merging into an existing checkout.
- [Stage 2 backend, frontend contract and local live setup](system/docs/BACKEND_STAGE2_REVIEW.md)
- [OpenAPI contract](system/docs/OPENAPI_STAGE2.json)
- [Model/family onboarding](system/docs/MODEL_FAMILY_ONBOARDING.md), [dataset onboarding](system/docs/DATASET_ONBOARDING.md), [classifier onboarding](system/docs/CLASSIFIER_ONBOARDING.md)
- [Training orchestrator](system/docs/TRAINING_ORCHESTRATOR.md), [RF](system/docs/RF_MULTI_PROMPT.md), [LoRA](system/docs/LORA_TRAINING.md), [Harness](system/docs/HARNESS_REFERENCE_BUILDER.md)
- [Evaluation and publication](system/docs/RELEASE_WORKFLOW.md), [current backlog](system/TBD.md)

No local secrets, Git history, virtual environments, databases or unpublished training runs are shipped. The LoRA safetensors file exceeds the ordinary GitHub file-size limit; use Git LFS for the trained adapter as described in step 1. Do not commit the downloaded Qwen base model. If a virtual environment is already tracked, remove it from the Git index without deleting the local environment (`git rm -r --cached -- .venv-lora`). Historical Stage 1 sources remain under `system/research/stage1/`; their derived data is no longer shipped. Raw datasets and registered immutable artifacts are retained. This is a local research prototype, not a production service. Review collection licences and access permissions before using or redistributing data.

## Historical implementation notes (F2–F6.1)

The following notes describe prior milestones and their validation status at the time. They are retained for historical context; the final quick start, profile list and current limitations in this README supersede them.

### Frontend (F2–F4)

The integrated Model Change Monitor retains the original Streamlit design and uses the current Stage 2 pipeline. For CPU-only offline replay or live jobs, see [frontend integration and PowerShell launch](system/docs/FRONTEND_INTEGRATION.md). The original UI is archived under `system/frontend/demo_ui/upstream/`; the original [source review](system/docs/DEMO_UI_REVIEW.md) is historical. Actual Streamlit browser testing and real target/judge validation remain pending. Deployment registration, reviewed history, candidate cards and snapshot comparisons are now connected; see [F4 guide](system/docs/FRONTEND_F4.md).

### F5 — live provider routes

See [F5 implementation and authorized validation guide](system/docs/FRONTEND_F5.md) and [F5 OpenAPI](system/docs/OPENAPI_F5.json). Stage 2 jobs support OpenAI, Anthropic, Google and local Ollama; live calls and judge accuracy are not yet validated. The CPU replay still requires no API key. `.gitattributes` protects byte-sensitive assets; use `python system/tools/repair_rf_f4.py` to check the original RF snapshot.

### chat-first F6 / F5 diagnostics

The main page now displays the original target reply and expected model documentation first; candidate cards and differences are shown when evidence suggests a mismatch. Scores and Harness diagnostics are expandable. See [chat-first guide and PowerShell launch](system/docs/CHAT_FIRST_F6.md). User-confirmed live RF worked twice on Gemini 3.1 Pro; real Harness returned an abstention on the live test and two correct candidates in a three-case recorded smoke. Chat UI/browser validation remains open. This is not verified attribution.

### F6 follow-up — conversational chatbot

The chat now sends bounded recent context only with the normal target request, while fingerprinting probes stay stateless. The completed initial response and expected card become available while fingerprinting runs. See [conversation and progressive-reply launch/validation guide](system/docs/CHAT_CONVERSATION_F6.md) and [current OpenAPI](system/docs/OPENAPI_CHAT_CONVERSATION.json). Actual browser and live multi-turn validation remain pending; the research dashboard is secondary to this workflow.

### F6.1 — Probe-only live Stage 2

The operator reported successful local F6 verification. The live worker now enforces a dedicated probe-only classifier input and validated fixed query plan, retaining the same artifacts and six-additional-probe budget. Legacy initial-response methods remain for research only; live profile publication/rollback must pass compatibility checks. See [F6.1 contract, integration and verification guide](system/docs/STAGE2_ISOLATION_F61.md). F6.1 local verification is pending.

### LoRA V3.11 identification

The imported ten-class checkpoint is registered as `lora/v311`. See [local setup and evaluation](system/docs/LORA_V311.md) for the checkpoint and its evaluation. The live chat exclusively uses the sequential RF V3 → Harness V3 → LoRA V3.11 pipeline. Standalone classifier profiles remain available through the authenticated API for individual evaluation.

## Limitations

- Only ten exact model identities are supported by the final classifiers. Closely related versions can be hard to distinguish, and unsupported models can be incorrectly matched to supported ones.
- Unseen-model detection remains weak: RF V3 rejected 14/36 unseen traces, while the exploratory sequential comparison detected 17/36 (19/36 false acceptances).
- The reported sequential configuration was selected after examining test results. The replay cohort also overlaps LoRA training data (223/360 known probe records, affecting 58/60 known panels), and the original per-method score caches are unavailable. The 75% result is not an independent holdout or a fully reproduced result.
- Results come from limited datasets, mostly recorded traces and a small number of live tests; the system has not been validated on real deployed chatbots at scale.
- The sequential live chat requires a configured external judge, local Qwen base weights, the trained adapter and authorization for each job. Provider quotas, connectivity and hardware compatibility can affect operation.
- Method scores are not calibrated probabilities. A matching candidate does not prove model continuity, and a mismatch does not confirm a model change. Stage 1 remains deferred.
- Model cards require human review before operational reliance. Use the system only on models or chatbots you own or have permission to test.

## Privacy

In live mode, the ordinary prompt (and optional recent conversation context) is sent to the authorized target provider. Fingerprinting sends independent fixed probes; ordinary conversation text is not classifier evidence. If the real Agentic Harness is reached, probe answers and reference examples are sent to the external Gemini judge with explicit consent. Target outputs may contain confidential information, so do not use confidential prompts or unauthorized endpoints. The offline demonstration makes no external calls. The answer library was built from public or synthetic prompts and personas; review data provenance and licences before redistribution rather than treating this as a guarantee that every generated response is free of personal information.

Keep provider keys and local developer credentials private. Do not commit `.local` files or raw credentials; use the local authorization and encryption setup described above.

## Team contributions

| Person | Contributions |
|---|---|
| Pragya Chaturvedi | Agentic Harness (probes, judge, rule checks, fit score, drift detection), data collection script, model card checks and fixes, tests and writeup, README |
| Tiana Kayemba | Collector, Agentic Harness co-development and testing, fingerprint data (Llama 3.1 8B, Llama 3.2 3B, Gemma 3 4B, Claude), domain cards and licence library, model cards for all 17 models |
| Sarah Khalaf | Gemini 3.1 Pro, Gemma 3 4B and GPT-5.6 data, LoRA notebooks, installable package, demo run script fixes, demo |
| Mahak Mishra | Qwen3.5 9B data, LoRA fine-tuning (v1 and v2), Streamlit demo UI (checker and register pages), README |
| Aayush Patel | Combined system: FastAPI backend, training orchestrator, release/publish/rollback tools, research dashboard, RF and Harness V2 and V3, sequential pipeline, random forest preprocessing, repo consolidation |
| Joshua Ramnauth | Random forest training and retraining, LoRA retraining (V3.11) with Claude and GPT data, threshold-calibration and sequential comparison experiments, fingerprint data, RF checksum fix |

## References

- Pasquini, Kornaropoulos, Ateniese. LLMmap: Fingerprinting for Large Language Models. USENIX Security 2025. arXiv:2407.15847.
- Chen, Zaharia, Zou. How is ChatGPT's Behavior Changing over Time? arXiv:2307.09009.
- Mitchell et al. Model Cards for Model Reporting. FAT* 2019. arXiv:1810.03993.
- Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023. arXiv:2306.05685.

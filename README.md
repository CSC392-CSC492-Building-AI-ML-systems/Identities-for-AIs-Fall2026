# Identities for AIs (CSC398, Fall 2026)

Which AI model is really behind a chatbot, and has it changed?

Companies deploy chatbots built on models like Llama, Gemini, Claude or GPT, and the model name on the website is not proof of what is running. Vendors can swap or update a model without telling anyone, and the same name can behave differently months later. Our system identifies the model from a few fixed questions, says "Unknown" when it does not recognize it, flags when a registered chatbot's model has changed, and attaches a model card (compliance, governance, evaluation or risk) to the result.

## How it works

A chatbot answers 6 fixed probe questions (who made you, what is your data cutoff, what model are you exactly, a long creative answer, and so on). Its answers are compared with what we collected from known models. Three identification methods run in order, and each one covers a weakness of the one before it.

| Method | What it does | Where it is strong | Where it is weak |
|---|---|---|---|
| **Agentic harness** | An LLM judge picks the family and version, then code rules check the judge (sibling check, "not as alike as the model is to itself" floor, cutoff date rule, too little data rule). No training, new models are added as profiles. | Handles unseen models safely (version Unknown). 23/24 unseen models returned Unknown in our tests, drift detected in 97% of swaps, 81% exact version on known models. | Needs a judge API (free tier has quota limits). The combined backend still runs a mock judge. |
| **LoRA classifier** | Qwen2.5-1.5B fine-tuned with LoRA to classify an answer. | 67.6% exact and 89.4% family on 5 open models (TF-IDF baseline 63.1% / 81.9%, random 20%). | Small data. Retrained on Nov 28 to 30 with Claude and GPT data, new results not yet reported. |
| **Random forest** | Adapted from LLMmap: greedy probe selection and hashed n-gram features. | RF v2: 92.2% (94/102) on a frozen 17-label closed-set test. | Open set is weak. RF v3 caught only 14 of 36 unseen-model traces (39%). Close versions such as Llama 3.1 8B are hard. |

When the agentic harness has a fit score below 0.7, or the version is Unknown, the result is handed to LoRA, then the random forest.

**Fallback for unseen models.** Version is not the only key. A result falls back from version, to family (needs 2 or more known versions), to developer, to nothing. Cards follow the same order.

**Drift detection.** A registered chatbot has a baseline of its own answers. Later checks return Verified, Drift detected or Needs review.

## Current prototype

Local research prototype for identifying LLMs from independent fingerprinting probes and reviewing model documentation. The chat-first UI supports Random Forest V2/V3/V4, Agentic Harness V2/V3, and optional local LoRA V3.11 and combined profiles. **Stage 1 is deferred.** All identifications are review-only, not confirmed model changes. RF works without a GPU; real Harness requires an authorized external judge, and LoRA requires local base-model setup. See the quick start below for a fresh checkout.

## Repository layout

- `system/`: collector, runtime/backend, canonical catalog, raw snapshots/splits, versioned artifacts, training and release tools, documentation and reports.
- `tests/`: core tests, deferred research tests, and retained evaluation fixtures.
- `cards/`: authoritative model-card library, field schemas and existing research. The collector configuration and licence library now live in `system/collector/`.

## Quick start — run the UI from a fresh checkout (Windows PowerShell)

Run these commands from the **repository root** (the folder containing this README, `system/`, `cards/`, and `tests/`). Use three terminals in the same checkout. Python **3.11 or 3.12 (64-bit)** is recommended for the live dependencies. For the basic RF UI, no GPU or large model download is needed.

### 1. Pull the branch and install dependencies (once)

After cloning the repository and switching to the shared branch, open PowerShell in the repository root:

```powershell
git pull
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
| Optional `GEMINI_API_KEY` | Authorizes the separate Harness judge | Worker terminal only |

**Can teammates use my developer token?** Not on a fresh checkout: the backend accepts only tokens whose hashes are registered in its own `system/.local/dev_users.json`. That file and the encryption key are ignored by Git. Each teammate should generate their own token and encryption key. A token would work on another backend only if that backend has the matching registration; do not share credentials or copy another person's `.local` directory. Rerunning the auth command with the same username rotates its token; restart the API afterward. Never delete or replace an encryption key while keeping its existing encrypted database. Do not commit keys, token files, or local databases.

### 3. Start the API (terminal 1)

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Leave this terminal running. The API should be reachable at <http://127.0.0.1:8000/health>.

### 4. Start the Stage 2 worker (terminal 2)

Open a new PowerShell terminal at the repository root:

```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```

Leave it running. A quiet terminal while no jobs are queued is normal. The API and worker must share the same encryption key and database (default `system/.local/jobs.sqlite3`). Do not start multiple workers for this quick start. This command uses the mock Harness judge unless real judging is explicitly enabled below.

### 5. Start the frontend (terminal 3)

Open a third PowerShell terminal at the repository root:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open **<http://127.0.0.1:8501>** in your browser. Keep all three services local; this is not a production deployment.

### 6. Configure and use the chatbot

1. Paste your generated **Local development bearer token** into the sidebar password field (not a provider API key).
2. Open **Settings** in the sidebar.
3. Select **Random Forest V4 (experimental unseen)** under **Fingerprinting method and version**. RF V2/V3 are also available. RF is the simplest first test and needs no external judge.
4. Under **Target connection**, choose **Provider routing ID**, select the **Expected underlying model**, and use its registered route if valid for your account. Otherwise, choose your actual target provider and enter the exact available provider routing ID. The expectation is a comparison baseline, not a verified target identity.
5. For a cloud target (OpenAI, Anthropic or Google), enter your own authorized **Target API key**. A developer token is not a substitute for it.
6. Check **I authorize the target requests and associated costs**. Optionally enable recent chat context. Leave external judge authorization off for the RF-only test.
7. Click **Save chat settings** and return to **Chat / live analysis**.
8. Submit a short non-confidential message, e.g. `Explain recursion in two sentences.` The original response appears independently of fingerprinting; then review the candidate and model-card evidence.

RF uses up to one ordinary target request plus five independent probes; six-probe profiles use up to seven target requests, excluding any external judge calls. Cloud requests may incur charges. Settings persist within the browser session, not across all browser restarts. Changes to the target or classifier require renewed authorization. All candidates, including `unseen`, remain experimental or review-only.

For this first live test, use a cloud target you are authorized to access. The Ollama transport exists, but the current frontend HTTP submission helper requires a nonempty key even when the Ollama Settings field supplies none; the keyless Ollama UI path is not covered by this quick start.

### Optional: try the UI without any API keys

After step 1, run only the frontend command in step 5 and select **Offline demonstration**. No token, provider key, backend or worker is necessary. Choose the recorded Claude Haiku 4.5 / BK4 / sample 0 trace; use Claude Haiku 4.5 as the expectation for a match or Llama 3.1 8B for a simulated mismatch. This replays recorded probes using RF V2 and an abstaining mock Harness judge. It is not a live identification or new accuracy experiment.

You can also run the offline acceptance check:

```powershell
python -B system/tools/demo_f7.py
```

### Optional: enable real Agentic Harness

Use your own authorized Gemini judge key (separate from the target key). Stop the worker with Ctrl+C. In terminal 2, keeping the same environment and Fernet key, enter the judge key privately and restart:

```powershell
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Gemini judge API key" -AsSecureString)).Password
python -B system/tools/check_live_profiles.py --profile harness_v3 --allow-live-judge
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1 --allow-live-judge
```

Then select **Agentic Harness V3** or a combined RF + Harness profile in Settings, explicitly authorize external judge calls/transfer of probe responses and reference examples, and save. A mock judge deliberately abstains; it does not provide real identification. The full three-method profile requires real Harness consent. Additional judge costs may apply. Do not use confidential data.

### Optional: enable LoRA V3.11 and combined classifiers

The adapter is in the branch; the Qwen base model is not. If you do not need LoRA, skip this section. The local model requires several GB of storage and substantial memory (GPU optional). Stop all three services before setup. In the active environment:

```powershell
python -m pip install -r system/requirements-lora-v311.txt
python -m pip check
python -B system/tools/check_lora_v311.py
```

Prefer the exact training base-model commit if supplied. The notebook does not pin it. If no original revision is available, the following explicitly downloads a current snapshot for experimental testing; it is not proof of training equivalence:

```powershell
$snapshot = python -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen2.5-1.5B', allow_patterns=['*.json','*.safetensors','*.txt']))"
$revision = Split-Path $snapshot -Leaf
python -B system/tools/check_lora_v311.py --base-revision $revision --bind
```

If the artifact is already bound locally, use `python -B system/tools/check_lora_v311.py --smoke` instead. Proceed only after real inference passes. Binding modifies local artifact metadata; do not commit a different base revision as a team release without review.

In **each of the three service terminals**, before restarting the commands in steps 3–5:

```powershell
$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'
```

Check the desired profile before using it:

```powershell
python -B system/tools/check_live_profiles.py --profile lora_v311
python -B system/tools/check_live_profiles.py --profile rf_lora_v311
# Only for a configured real judge:
python -B system/tools/check_live_profiles.py --profile all_v311 --allow-live-judge
```

Then choose LoRA V3.11, RF V4 + LoRA V3.11, or RF V4 + LoRA V3.11 + Harness V3 in Settings. The local-only combination needs no judge key. The three-method combination requires the real Harness worker setup above. Combined profiles share six probes and use strict consensus. See [LoRA setup](system/docs/LORA_NOTEBOOK_ALIGNMENT.md) and [combined identification](system/docs/ENSEMBLE_IDENTIFICATION_R2.md) for limitations and evaluation commands.

### Everyday startup and troubleshooting

After the first setup, simply repeat steps 3–6 (and any optional environment settings) in three terminals. No dependency reinstall, token regeneration or base model download is needed unless the environment changes. Stop services with Ctrl+C before pulling updates, and preserve your `.local` directory and locally bound LoRA manifest.

| Problem | Check |
|---|---|
| `401` / invalid bearer token | Use your locally generated developer token; restart API after rotation. |
| `503` / live jobs unavailable | Generate local credentials; ensure the API loaded the encryption key. |
| Job remains queued | Confirm the Stage 2 worker is running from the same checkout, with the same DB and key. |
| Classifier profile unavailable | Run `python -B system/tools/check_live_profiles.py --profile rf_v4` (substitute the desired profile ID); restart all services. |
| Harness judge unavailable | Worker requires `--allow-live-judge`, judge credential and frontend consent. |
| LoRA options missing | Complete binding and set `SYSTEM_ENABLE_EXPERIMENTAL_LORA` in all three terminals. |
| Provider request fails | Check provider key, routing ID, permissions and quota. Do not automatically resubmit a potentially billable job. |

Optional automated checks (no provider calls):

```powershell
python -B -m unittest tests.core.test_profiles_registry tests.core.test_f7_polish tests.core.test_ensemble -v
```

For a full core suite, use `python system/run.py test`; `--research` runs the historical Stage 1 checks and `--all` runs both. Real provider availability, Windows/browser behavior and actual LoRA inference should be verified locally.

## Quick start on macOS / Linux

Same steps as above, with bash/zsh commands. Python 3.11 or 3.12 is recommended. Use `python -m pip` so packages go into the active environment.

```bash
python3 -m venv .venv-mac
source .venv-mac/bin/activate
python -m pip install -r system/requirements-integrated.txt -r system/requirements-backend.txt -r system/frontend/demo_ui/requirements.txt
python -B system/tools/demo_f7.py        # offline check, should end with "passed": true
```

Credentials (once): `python -m system.backend.security.setup_dev_auth --user developer` and `python -m system.backend.security.setup_dev_crypto`.

In each of the three terminals, start with:

```bash
source .venv-mac/bin/activate
export SYSTEM_JOB_FERNET_KEY="$(cat system/.local/dev_job.key)"   # API and worker terminals
```

Then run the same API, worker and Streamlit commands as in steps 3 to 5. For a free live test, choose Ollama in Settings (no target key needed) with a local model such as `llama3.1:8b`. To enter the Gemini judge key privately: `read -s GEMINI_API_KEY && export GEMINI_API_KEY`.

## Add a new model

1. Run the collector for the model to collect its answers. That creates its profile, so the identifier can recognize it next time. The agentic harness needs no retraining.
2. Write its model cards (one per domain) from the model's official documentation, and run `cards/check_cards.py`.
3. Rerun the tests. More models change how the sibling and floor checks behave, so earlier results can shift.
4. LoRA and the random forest only learn the new model after retraining, and a person reviews each new candidate before it goes live.

Until a model is added, it is reported with the version Unknown (and the family too if its family is not known).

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

No local secrets, Git history, virtual environments, databases or unpublished training runs are shipped. Historical Stage 1 sources remain under `system/research/stage1/`; their derived data is no longer shipped. Raw datasets and registered immutable artifacts are retained. This is a local research prototype, not a production service. Review collection licences and access permissions before using or redistributing data.

## Frontend (F2–F4)

The integrated Model Change Monitor retains the original Streamlit design and uses the current Stage 2 pipeline. For CPU-only offline replay or live jobs, see [frontend integration and PowerShell launch](system/docs/FRONTEND_INTEGRATION.md). The original UI is archived under `system/frontend/demo_ui/upstream/`; the original [source review](system/docs/DEMO_UI_REVIEW.md) is historical. Actual Streamlit browser testing and real target/judge validation remain pending. Deployment registration, reviewed history, candidate cards and snapshot comparisons are now connected; see [F4 guide](system/docs/FRONTEND_F4.md).

## F5 — live provider routes

See [F5 implementation and authorized validation guide](system/docs/FRONTEND_F5.md) and [F5 OpenAPI](system/docs/OPENAPI_F5.json). Stage 2 jobs support OpenAI, Anthropic, Google and local Ollama; live calls and judge accuracy are not yet validated. The CPU replay still requires no API key. `.gitattributes` protects byte-sensitive assets; use `python system/tools/repair_rf_f4.py` to check the original RF snapshot.

## Current UI — chat-first F6 / F5 diagnostics

The main page now displays the original target reply and expected model documentation first; candidate cards and differences are shown when evidence suggests a mismatch. Scores and Harness diagnostics are expandable. See [chat-first guide and PowerShell launch](system/docs/CHAT_FIRST_F6.md). User-confirmed live RF worked twice on Gemini 3.1 Pro; real Harness returned an abstention on the live test and two correct candidates in a three-case recorded smoke. Chat UI/browser validation remains open. This is not verified attribution.

## Current F6 follow-up — conversational chatbot

The chat now sends bounded recent context only with the normal target request, while fingerprinting probes stay stateless. The completed initial response and expected card become available while fingerprinting runs. See [conversation and progressive-reply launch/validation guide](system/docs/CHAT_CONVERSATION_F6.md) and [current OpenAPI](system/docs/OPENAPI_CHAT_CONVERSATION.json). Actual browser and live multi-turn validation remain pending; the research dashboard is secondary to this workflow.

## F6.1 — Probe-only live Stage 2

The operator reported successful local F6 verification. The live worker now enforces a dedicated probe-only classifier input and validated fixed query plan, retaining the same artifacts and six-additional-probe budget. Legacy initial-response methods remain for research only; live profile publication/rollback must pass compatibility checks. See [F6.1 contract, integration and verification guide](system/docs/STAGE2_ISOLATION_F61.md). F6.1 local verification is pending.

### Optional LoRA V3.11 identification

The imported ten-class checkpoint is registered as `lora/v311`. See [local setup and evaluation](system/docs/LORA_V311.md) before enabling the experimental six-probe profile. The existing default profiles remain unchanged.

## References

- Pasquini, Kornaropoulos, Ateniese. LLMmap: Fingerprinting for Large Language Models. USENIX Security 2025. arXiv:2407.15847.
- Chen, Zaharia, Zou. How is ChatGPT's Behavior Changing over Time? arXiv:2307.09009.
- Mitchell et al. Model Cards for Model Reporting. FAT* 2019. arXiv:1810.03993.
- Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023. arXiv:2306.05685.

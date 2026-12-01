# F6.3 — Chat settings, profile selection, model and artifact registry

This update is based on F8 open-set V3. It adds user-selectable fixed, versioned review profiles, a dedicated Settings page, a theme-compatible UI, and a local developer registry. No existing classifier is retrained, no new model is fabricated, and the old worker default remains V2. The profile list is an explicit server-owned allowlist; new reviewed releases can be added to `system/backend/services/profiles.py` and the request schema, with a pinned trusted YAML configuration. It is not a dynamic arbitrary artifact loader.

## Install and launch (PowerShell, repository root)

Stop ALL old API, worker and Streamlit processes and finish any queued jobs before merging. Overlay the incremental ZIP on F8 or use the full archive. Do not overwrite teammate edits to the same files without reviewing them. Keep `.venv-lora`, local auth, encryption key and databases. Back up local databases. No schema migration or new dependency is needed.

Terminal 1:
```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```
Terminal 2:
```powershell
.\.venv-lora\Scripts\Activate.ps1
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```
Terminal 3:
```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```
Open localhost:8501. Enter the existing local bearer token in the sidebar, select Settings, choose the profile and target, authorize costs and save. Return to Chat. Credentials stay in the local Streamlit session and existing encrypted temporary job vault; do not expose the prototype to untrusted users. Clear settings when finished. Saved settings are not durable across server restarts. The setting applies to the next job, never changes running jobs. Changing only the fingerprinting profile does not reset the target conversation. Existing API clients omitting the profile use the worker's legacy default. Do not mix old and updated workers.

| Profile | Extra target probes | Judge |
|---|---:|---|
| RF V2 / V3 | 5 | None |
| Harness V2 / V3 | 6 | Real judge required |
| RF + Harness V2 / V3 | 6 | Optional real judge; otherwise mock abstains |

V2 is closed-set; V3 is experimental open-set. One ordinary request is additional to the above. The judge is separate from target calls. A selected profile is stored with config and manifest hashes in the encrypted queued job. Updated workers verify the snapshot and fail closed with PROFILE_UNAVAILABLE if incompatible or missing, before requesting the target or reading its key. An RF-only selection never contacts a judge. No automatic model identity acceptance. No changes to existing offline demonstration (V2), probe panels or Stage 1. The combined method runs fallback as before; review-only attempts do not establish a confirmed identity.

### Real Harness

To enable actual judging, configure the existing worker's `GEMINI_API_KEY` securely (do not paste a key into chat or commit it), restart Terminal 2 with `--allow-live-judge` appended to the normal worker command. Select a Harness profile and explicitly authorize the judge in Settings. Both operator enablement and job consent are required. Missing judge authorization/configuration must not produce a pretend Harness result. V3 judge availability and accuracy are not established by this update.

## Registry and adding a model

Registry sections show model/family metadata, collector routes, card file counts and optional structural audit, artifact manifests and optional checksum verification, dataset manifest/split inventory, review profiles and local release receipts. Declared support is not proven accuracy, readiness or runtime activation. The read-only pages require no external API requests.

Add new model: enter canonical ID, display name, family ID/name, developer, supported provider, exact route, access, HTTPS source and researcher. Validate and preview. A new family requires explicit permission. Download the spec for the existing CLI, or explicitly enable the local developer write feature before launching Streamlit:
```powershell
$env:SYSTEM_ENABLE_LOCAL_MODEL_ONBOARDING = '1'
```
Review the exact preview and confirm registration. This invokes the existing locked identity registration workflow, not a separate registry. It adds a catalog entry and a disabled collector route; no API keys, dataset records, cards, trained weights, classifier support or releases are automatically changed. Writes are for a trusted local operator only; not suitable for public hosting. Restart all three services to refresh catalog references. Use Settings to select the new expected identity and its registered route. The selected provider must actually serve that route. V3 might reject it as unseen or incorrectly match an existing known label; registering it alone cannot teach the classifier to identify it. Existing known labels in V3 remain unchanged, and `unseen` is reserved.

For individual recognition, use the downloaded single-model collection YAML (only that model enabled) and the displayed dry-run command. Check the provider route, costs, credentials, provenance and collection parameters first. Use a fresh output directory with `--out`, an approved persona/sample schedule and the same prompt/temperature settings as the comparable known dataset. The dry-run is a one-sample illustration only, not a sufficient training dataset. Do not train on reserved evaluation-only unseen data. Collect complete panels for all intended known identities, register a new known dataset snapshot, split by persona, prepare a fresh training config with unused artifact IDs, run `system/run.py training plan`, and explicitly approve training/rebuilding and evaluation. See `MODEL_FAMILY_ONBOARDING.md`, `DATASET_ONBOARDING.md`, `TRAINING_ORCHESTRATOR.md`, `OPEN_SET_V3.md` and `RELEASE_WORKFLOW.md`. The downloaded onboarding spec can also drive the existing card draft and publish workflow. No automatic billable collection or retraining from the UI. Unsupported endpoint protocols or custom URLs require a new reviewed transport; current supported providers are OpenAI, Anthropic, Google and local Ollama.

## Theme and local validation

The old global white/background and black-input overrides were removed. Native Streamlit widgets, alerts, expander colors and code blocks follow the selected light/dark theme. Custom headings inherit foreground and long text is allowed to wrap. Matrix colors have paired opaque foreground/background colors with computed contrast at least 4.5:1. Status labels remain textual; green matching candidate does not mean verified attribution.

Run from repository root:
```powershell
python -B -m unittest tests.core.test_profiles_registry -v
python -B -m unittest tests.core.test_chat_conversation tests.core.test_chat_first tests.core.test_backend_live_jobs tests.core.test_frontend_f5 tests.core.test_backend_deployment_jobs tests.core.test_research_dashboard tests.core.test_open_set_v3 -v
```
In the browser: switch light/dark via native Streamlit settings; inspect chat, cards, matrix, buttons and inputs. Save RF V3, send an authorized test prompt and verify artifact ID and exactly five additional probes on success; switch to RF V2 and compare. Verify combined V3 and real Harness only if authorized and configured. Try invalid registration and a valid preview (no writes), then register only a genuine target. Confirm registry/Settings reflect the entry after restart. The offline page remains V2. Actual browser rendering, Windows and paid provider calls are not independently verified in this environment.

## Next research and application work

Real Harness V3 on the same matched 96-case reconstructed cohort is available using the existing evaluator. Start with an explicitly authorized 16-case round-robin smoke test; it sends probe/reference text to the judge, potentially billable, and no new target calls. Run only if the configured judge is available and your team approves transfer and cost.
```powershell
python -B system/tools/evaluate_open_set.py --artifact harness/v3 --max-cases 16 --allow-live-judge --output system/reports/harness_v3_live_smoke.json
python -B system/tools/evaluate_open_set.py --artifact harness/v3 --max-cases 96 --allow-live-judge --output system/reports/harness_v3_live_test.json
```
The second command is the matched cohort, not a fresh independent test; do not tune using it. Compare known accuracy, unseen recall, abstentions/errors and latency with the RF report; do not treat raw scores as probabilities. F7 is application polish and verification. Open-set improvement, larger query panels, validated LoRA, fully automated data-collection/training triggers and profile publication remain future work. A fresh model-disjoint evaluation cohort is needed after development decisions based on the six previously held-out identities.

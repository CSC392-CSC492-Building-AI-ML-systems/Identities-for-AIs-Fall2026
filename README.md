# Identities for AIs — fingerprinting research prototype

Root-layout release. The supported workflow collects LLM responses, onboards datasets and identities, trains or refreshes Stage 2 classifiers, evaluates candidates, and serves review-only results. **Stage 1 is deferred.** LoRA training is implemented but a new real checkpoint has not yet been trained or evaluated. The CPU demo uses RF v2 and Harness v2 (mock judge). Do not interpret candidate results as verified changes.

## Repository layout

- `system/`: collector, runtime/backend, canonical catalog, raw snapshots/splits, versioned artifacts, training and release tools, documentation and reports.
- `tests/`: core tests, deferred research tests, and retained evaluation fixtures.
- `cards/`: authoritative model-card library, field schemas and existing research. The collector configuration and licence library now live in `system/collector/`.

## Quick start (Windows PowerShell, repository root)

Use Python 3.11+ and a new environment, or reuse a compatible environment. No GPU or API credentials are needed for the offline demo.

```powershell
python -m venv .venv-demo
.\.venv-demo\Scripts\Activate.ps1
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python system/run.py config config/experiments/live_stage2_review.yaml --require-ready
python system/tools/demo_stage2_replay.py
python system/run.py test
```

If activation is blocked, use the environment's `python.exe` directly (`.\.venv-demo\Scripts\python.exe` instead of `python`). The default test command runs the core suite from the root. Use `python system/run.py test --research` for historical Stage 1 research checks, or `--all` for both. Run filtered checks from the repository root, e.g. `python -B -m unittest tests.core.test_backend_stage2 -v`.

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

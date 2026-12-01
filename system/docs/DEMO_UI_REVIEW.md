# Demo UI branch review and integration plan

## Scope and verification

Source: `Identities-for-AIs-Fall2026_demoUI.zip`. Compared with `Identities-for-AIs-Fall2026_consolidated_root.zip`. Extracted six UI source files, preserved exact contents. Archived the original test module with a `.source` suffix so it does not run against the wrong backend. No frontend migration or live provider invocation performed. Streamlit unavailable in the execution environment, so no browser/render test. In an isolated copy of the original layout and dependencies, with API credentials unset, `python -m pytest test_ui.py -q -k 'not live' --disable-warnings` returned **17 passed, 8 deselected in 5.01s**. This is the original branch's plumbing/offline test suite, not a test of our integrated UI or model accuracy.

## What exists

- `app.py`: Streamlit page switcher, bank-themed styling, check and register pages, model/domain/deployment selectors, six editable answer boxes and probe text, simulated/real judge toggle, fit bar with a 70% line, status banner, developer/family/version, rationale, domain cards and raw card JSON. The register page validates names, allows replacement, and selects BK1–BK4.
- `backend.py`: direct Python import of `agent/identify_api.py`, replay loader choosing first nonempty response per probe for selected persona, static 11-known/3-never-seen model mapping, JSON deployment file discovery, subprocess baseline registration with `--replay`, mock or Google judge. The target itself is not queried by this UI. Real mode calls the judge, not the target. The mock label and handoff notice do not execute a fallback method.
- `test_ui.py`: plumbing, replay, fixed-judge drift, card shape and optional live judge tests. Tests check legacy behavior, not current acceptance policy. The `live` decorator is actually `pytest.mark.skipif`, so use `-k 'not live'` rather than relying on the README's marker filter.
- `requirements.txt`: streamlit, pyyaml. `run_demo.sh`: Bash launcher. Original README references a `.streamlit/config.toml` file not present in the archive.

## Integration gap matrix

| Area | Existing UI | Consolidated system / required change |
|---|---|---|
| Target input | Model dropdown and six replayed/pasted answers | Prompt input, provider/routing ID or saved deployment, password-masked target key; live job submit and poll |
| Replay | Raw collector first nonempty response per probe | Reuse actual fixed-panel replay loader; exact model/persona/sample, complete panel, successful blanks preserved, simulated vs recorded vs live evidence explicit |
| Backend | Direct v1 agent import and subprocess | Thin HTTP client to existing FastAPI; no second inference pipeline |
| Classifiers | Harness only; handoff text says LoRA then RF | Configured Stage 2 order LoRA (not configured), Harness v2, RF v2; expose method candidates, query reuse, scores, agreement |
| Acceptance | Legacy 70% fit marker and confirmed statuses | Review-only result, no calibrated threshold, no automatic model/drift claim, method scores not interchangeable probabilities |
| Deployment | Local JSON files, overwrite allowed | Existing owner-scoped deployment endpoints, append-only manually reviewed baseline history, pin baseline at job submission |
| Model card | Old inferred card direct from agent | Existing authoritative model-card endpoint, candidate references labeled unconfirmed, reviewed baseline comparison only; card coverage remains incomplete |
| Model list | Hard-coded 11+3, wrong `claude-haiku-5-5` canonical key | Catalog 17, use metadata/actual support/fixture coverage; no false unknown-model demonstrations |
| Job handling | Blocking synchronous call and spinner | queued/running/completed/failed polling, timeout and retry UX, distinguish job completion from successful inference |
| Secrets/consent | Judge from old collector/.env | Existing localhost dev bearer token and user-supplied target key, separate explicit judge consent, no secrets logged or stored in UI; judge credential worker-only |
| UI tests | Legacy backend tests | API client tests with mocked HTTP, Streamlit AppTest when available, offline actual RF replay, real authorized smoke tests separately |

### Specific pitfalls

Replay loader drops blanks and may mix sample indices; switching to a model with missing responses leaves old text in session_state because only returned probe IDs are updated. It uses fixed BK1 on check page even though registration supports four personas. `available_models()` falls back to all labels when no raw dirs exist; folder existence is not proof of full probe coverage. The legacy result is rendered only during the Check button's rerun, so persist the latest result explicitly with its request context. Existing 70% fit threshold is historical and must not be reused as a calibrated confidence bar. UI's unknown examples are not unseen by RF v2/Harness v2; unknown-family detection is deferred. No Stage 1 integration.

## What else was found in the branch

Six Agentic core files (`identify.py`, `identify_api.py`, `probe_identify.py`, `check_chatbot.py`, `card_lookup.py`, `test_rules.py`) are byte-identical to pinned Harness v1. Do not duplicate. Old `agent/deployments`, results, historical unified pilot reports and `.git` excluded. Cards: 23 identical, 30 changed; changes include 25 domain YAMLs, grouping families more narrowly, a Llama governance update, and five library/docs files. The branch removes the `researched_by` header requirement and uses old collector paths. Do not merge automatically; retain consolidated card paths and provenance policy. Collector: six additional model routes plus removal of GPT TODO placeholders, previously disabled routes enabled; IDs/account availability/cost not verified. Review and keep disabled by default until approved. The branch adds `collector/prompts/probe_prompts.yaml` to its collector; compare with canonical pinned probe definitions before adopting. 10,075 raw records; 9,176 exact matches to existing registered snapshots, 899 new IDs, no conflicting existing IDs. All new records are nonempty no-error rows in `collector/data/raw/gemma3-4b/training_v1.jsonl`. Not onboarded; use existing dataset onboarding after provenance/coverage review, not concatenation. Exact changed file inventory in SOURCE_MANIFEST.json.

## Recommended implementation order

1. Integrate existing visual shell with a thin client. Use GET `/health`, `/api/v1/capabilities`, authenticated POST/GET `/api/v1/fingerprint/live-jobs` with `mode=live_stage2_review`, `use_stage1=false`, and `allow_live_judge=false` by default. Poll by job ID. Use the existing `result.ui_result` projection and method rows. Add an explicit CPU replay mode via the existing actual RF replay workflow; do not pass replay as live. The current replay CLI is not an HTTP endpoint, so expose a deliberate local replay adapter/endpoint or call the existing service locally without duplicating inference. 
2. Replace registration with POST `/api/v1/deployments` and explicit manual baseline review at POST `/api/v1/deployments/{id}/baselines`; list and history/changes endpoints; show candidate vs pinned prior but no confirmed drift. Add authoritative candidate-card lookup GET `/api/v1/models/{model_id}/card` only on explicit user selection, labeled reference. 
3. Validate offline UI with original shell styling and real RF weights; add deterministic fixture and HTTP client tests. Test PowerShell launch instructions, secret handling, errors and job state transitions. 
4. Authorized real OpenAI target check, optional separate real Harness judge, provider blank/refusal handling. Other provider transports remain pending. LoRA actual training remains deferred; display not configured. Keep Stage 1 and threshold work sidelined. 
5. Reconcile cards and collector updates separately. Add a clear demo narrative: recorded ground truth in replay, observed candidate(s), manual baseline confirmation, change not confirmed until accepted evidence. 

No production authentication work is proposed; use existing dev-only localhost boundary. The existing backend contracts are described in `system/docs/BACKEND_STAGE2_REVIEW.md` and `system/docs/OPENAPI_STAGE2.json`. This extraction does not implement any of the new UI/API work.

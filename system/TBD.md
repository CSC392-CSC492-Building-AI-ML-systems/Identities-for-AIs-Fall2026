# Final integration checkpoint — December 2, 2026

This supersedes earlier profile and infrastructure plans. Preserve the group's hierarchical card lookup and all recorded research artifacts. Live selection is restricted to RF V3, Harness V3, LoRA V3.11 and first-pass RF V3 → Harness V3 → LoRA V3.11 (0.45 / 0.85 / 0.65). No extra application pages or management milestones planned. Settings persistence restored; Gemini judge allowance 4096. See `docs/FINAL_SEQUENTIAL_INTEGRATION.md`.

- [x] Integrate exact first-pass policy, shared probes, early exit, review-only results, 4 live profiles and group card fallback.
- [x] Restore checkpoint and notebook, verify submitted adapter checksums and report provenance; 234 focused tests passed.
- [ ] Local LoRA real inference, Windows/browser acceptance and authorized judge/target verification.
- [ ] Recover Joshua's prediction caches or regenerate with explicit consent; evaluate a fresh independent holdout (test-selected thresholds and prior LoRA training overlap remain limitations).
- [ ] Final research demonstration and documentation; no automatic baseline promotion.

---

# Active roadmap — F7 checkpoint (December 1, 2026)

This summary supersedes conflicting historical priorities below; earlier entries are retained unchanged as implementation history.

| Workstream | Current status / next action |
|---|---|
| F6–F6.3 | Conversational chatbot, probe isolation, research dashboard, profile settings, registry and custom registration implemented; graphical verification of newer releases remains open. |
| F7 | Frontend polish and repeatable credential-free demonstration implemented. Run local browser/Windows acceptance in both themes; see `docs/PROTOTYPE_F7.md`. |
| F8 | RF V3 and Harness V3 experimental open-set candidates available. V2 remains default; profile selection is explicit per job. Validate real Harness with matched cohort and budgeted consent; do not interpret mock outcomes as accuracy. |
| Open-set research | Improve rejection via model-disjoint validation, collect fresh unseen test identities, compare known recognition and unseen recall. Expand query pool and evaluate greedy/random panels once coverage permits. |
| LoRA | Validate probe-only adapter, label order and base revision before enabling. |
| F9 | Complete reviewed custom-model collection/training/evaluation/publication workflow, version comparisons and explicit activation/rollback. No automatic paid collection or training from user conversations. |
| Documentation | Complete missing model cards and provenance metadata; check structural validity and routing consistency. |
| Production | Stage 1 disabled; production authentication, retention/deletion, security hardening and token-level streaming remain deferred. |

F7 verification: 10 new focused tests, 115 existing regression tests, two actual RF V2 recorded replay scenarios passed; zero external requests. Browser/Windows/local provider verification pending. Historical notes below may describe earlier completed or superseded tasks.


F7 profile troubleshooting update: explicit operator-disabled, judge-credential-missing, unsupported-worker and changed-profile failure codes; offline profile preflight including RF weight/ABI checks; constructed pipeline hash comparison. 49 focused tests passed on Linux, no external calls. Local cause of reported PROFILE_UNAVAILABLE remains to be confirmed using `docs/PROFILE_DIAGNOSTICS_F7.md`; no guard bypass or automatic retry.

---

# Current update — F8 RF/Harness V3 open-set candidates (2026-12-01)

- [x] Register immutable known and evaluation-only unseen snapshots from updated 16-model data; exclude six designated identities from fit/query selection/calibration/references. Protect evaluation-only data in training orchestration. Train RF V3 and build Harness V3, register both, retain default V2 worker and old artifacts.
- [x] Experimental RF max-score rejection (threshold 0.26, known-calibration-only), explicit unseen outcome for RF/Harness, mock/error distinct, review-only card behavior and dashboard support. Held-out matched RF cohort: known 51/60, unseen 14/36; overall 65/96. Weak unseen recall; no automatic activation. Harness actual judge accuracy pending. See `docs/OPEN_SET_V3.md`.
- [ ] Verify local candidate profile, run real Harness judge on approved matched cohort with explicit cost authorization; compare errors/coverage, and preserve old runtime. Complete interrupted broad regressions; Windows and graphical checks outstanding.
- [ ] Expand candidate prompt collection for unseen models too; reserve fresh model-disjoint holdout, test nested pseudo-unknown validation, novelty/margin and pooled outlier exposure separately. The now-observed six-model test is not a new untouched holdout. Validate probe-only LoRA; define open-set release gates and reviewed support-set changes before activation. Resume F6.3 registry and F7 polish, then continuous improvement automation.

---

# Current update — F6.2 research dashboard (2026-11-30)

- [x] Separate read-only Streamlit research page using existing report schemas: panel metrics, per-model/family performance and confusion heatmaps, greedy selection rounds and query budgets, paired release comparisons, dataset audits and overlap, historical experiment inventory and replay/Harness diagnostics. Default live profile displayed as configuration, not running-worker status. Optional owner-authenticated existing job GET projects method scores/status without displaying chat or judge payloads. No target/judge calls, training or publication from dashboard.
- [x] 11 dashboard tests and 103 existing focused regression tests passed on Linux; 23 supported report files, four unsupported files explicitly identified. UI tested through a call recorder, not actual Streamlit/browser. See `docs/RESEARCH_DASHBOARD_F62.md`.
- [ ] Local Windows/Streamlit checks for F6.1 and F6.2 (including heatmap and optional existing owned-job inspection). F6.3 read-only model/artifact registry next, then F7 polish. Source-pinned release evidence must be regenerated before publication; no changes to existing artifacts or runtime settings.
- [ ] Later: integrate teammates' updated artifacts, independent known-target evaluation, live diagnostic aggregation with approved ground truth and retention/privacy controls, calibrated scores, expanded query optimization and continuous improvement automation. No automatic promotion, training on ordinary conversations or unapproved paid calls.

---

# Current update — F6.1 Stage 2 probe isolation (2026-11-30)

- [x] Live Stage 2 strategy and method inputs contain only dedicated registered probe observations; ordinary prompt/reply/context are excluded. Stage 1 remains disabled. Legacy input contracts remain available for historical research.
- [x] Freeze and validate classifier-specific fixed probe panels, preserve shared caching and no retry on failed probes, reject legacy/undeclared/empty/conflicting/reserved/over-budget inputs before live calls. Live budget unchanged (six additional probes). Reviewed publication and rollback enforce live compatibility; historical RF v1 remains evaluable but cannot be restored as a live profile.
- [x] Nine new isolation tests and 305 other focused test executions passed on Linux, including actual RF v2 parity and compatible/incompatible rollback. No external calls or project artifact changes. See [`docs/STAGE2_ISOLATION_F61.md`](docs/STAGE2_ISOLATION_F61.md).
- [ ] Confirm F6.1 locally using existing environment and offline demonstration; source-pinned evaluation reports must be regenerated before future publication. F6.2 dashboard next, then F6.3 registry and F7 prototype polish.
- [ ] When teammates deliver updated artifacts: confirm probe-based adapter/ABI compatibility and exact prompt definitions; compare expanded greedy search against fixed/random panels on independent live or held-out cohorts. Investigate multiple optimized panels, adaptive query selection and calibrated early stopping separately. Any increase in live probe budget requires coordinated authorization and UI changes. Preserve the continuous classifier improvement docket below.

---

# Current update — F6 verification and continuous classifier improvement (2026-11-29)

## Current status and next milestone

- [x] F6 local verification completed, as reported by the local operator, including the Windows regression fix and graphical/conversational checks. The exact live logs and per-method results have not been independently archived in this update.
- [ ] F6.2: implement a separate read-only research visualization dashboard using existing evaluation reports and versioned artifacts. Surface evidence quality, per-class performance, method availability, probe budgets, candidate scores vs measured accuracy, and historical comparison limitations. No paid calls or training from page rendering.
- [ ] F6.3: implement the read-only model/dataset/artifact registry dashboard; F7: final prototype demonstration.

## Continuous classifier improvement — resume after team model handoff

- [ ] **Handoff and baseline:** obtain updated model/classifier code, artifacts, canonical identities and actual provider routing IDs, supported labels, preprocessing/feature ABI, prompt definitions, dependencies, training data/split hashes, provenance, and LoRA base revision/label order as applicable. Preserve the current live review profile and existing artifacts; register new versions, never overwrite old ones. Clarify the exact Claude Haiku version reported by the operator before comparing results.
- [ ] **Live quality investigation:** reproduce the reported Claude Haiku scores in the 0.5 range with authorized known-target trials. Record exact candidate accuracy, counts, per-model/family recall, competing candidates, abstentions/errors, score distributions, query counts and latency. The displayed RF `rf_predict_proba` is not measured accuracy or calibrated confidence; distinguish low scores from wrong predictions. Provider routing is a test label assumption, not independent proof of hidden model identity. Compare live vs replay with fixed probe definitions and compatible cohorts, and review potential distribution shift. Keep user prompts/replies and credentials out of exported metrics.
- [ ] **Method availability and combination:** verify real Harness separately with worker `--allow-live-judge`, its configured separate credential and explicit per-job consent. Current mock Harness intentionally abstains; RF v2 is the only real candidate producer in that mode. Validate new LoRA weights, pinned base and label order before enabling; compare methods individually, then evaluate fallback/consensus/other fusion strategies using matched cases and budgets. Preserve disagreement and abstention; do not average heterogeneous uncalibrated scores or force an identity. Keep Stage 1 disabled until separately validated.
- [ ] **Reproducible improvement cycle:** reuse `onboard-model`, dataset onboarding, `training plan/run/history`, `release evaluate/evaluate-run/publish/rollback/history` and the existing registry. After approved data changes, plan affected trainers, train/build fresh candidate versions, register and evaluate on validation, review per-class regressions and coverage, then evaluate a separately frozen holdout under the agreed protocol. Check historical reference overlap, unseen prompts/personas, unknown models/families, and avoid test-set tuning. Compare live performance with separately authorized evaluations where appropriate.
- [ ] **Continuous automation layer:** design an opt-in local/CI trigger for explicitly approved dataset or model revisions. Key runs by input hashes, method configuration and code/dependency versions; skip unchanged inputs, prevent duplicate/concurrent runs, persist run state, handle failures and partial runs safely, and produce reviewable reports. Use bounded compute/API budgets; no paid target/judge calls without explicit authorization. No training on ordinary chat logs by default; any future data collection must be consented, curated, privacy-reviewed and independently labeled rather than inferred from the system's own predictions.
- [ ] **Review gate and monitoring:** keep candidate registration distinct from publication and runtime selection. Define acceptance/regression criteria with the team after baseline review; track per-class and aggregate metrics, coverage, errors and costs across releases. Use existing explicit reviewed publication and rollback; restart the worker with the selected profile only after approval. Never automatically promote a candidate identity, rewrite a reviewed deployment baseline, activate an unvalidated artifact, or treat uncalibrated scores as certainty. Calibration, retention policy, unknown-model recognition and production authentication remain separate research/engineering tasks.
- [ ] **Automation acceptance tests:** unchanged inputs do not retrain; approved changed inputs create a versioned candidate; unapproved data, missing provenance and failed evaluations cannot publish; repeated triggers are idempotent; mock/partial evidence cannot publish; live consent is enforced; previous profile and artifacts survive failures and rollback. Validate new artifacts on the team's actual environments before marking live quality resolved.

Existing training-to-evaluation and reviewed publication are already implemented; the event trigger, live quality loop, and team-reviewed improvement policy are new work, not completed functionality. See `docs/TRAINING_ORCHESTRATOR.md` and `docs/RELEASE_WORKFLOW.md`. Prior entries below are retained as historical context and may include superseded status notes.

---

# Current update — frontend F5 live provider implementation

- [x] Stage 2 live target transport routes: OpenAI, Anthropic, Google and local Ollama; encrypted job provider routing, provider-aware deployment forms and CLI. Explicit completed text blanks, refusal text, reject incomplete/blocked/tool/malformed output; no target retry or redirect. Existing legacy paths remain OpenAI-only.
- [x] Bounded catalog-reference Harness v2 judge transport (one request for current algorithm, no retry/redirect, separate credential and explicit consent); pinned artifacts unchanged. 89 backend and 37 frontend tests passed (F5 module 21 including 11 inherited tests). No actual target or judge API call. Full core suite timed out during historical RF parity.
- [x] Git byte-preservation rules and checked F4 repair tool; 38 exact hashes in fresh F5. See `docs/FRONTEND_F5.md` and `docs/OPENAPI_F5.json`.
- [ ] F5 actual authorized live target and judge smoke/quality validation; model route availability, CPU Ollama performance, cost and distribution shift unverified. F6 actual Streamlit/browser/Windows validation, F7 final demo. Stage 1, actual LoRA training, threshold calibration, production auth and unknown-family detection deferred. Card/data reconciliation remains open.

Older entries below are historical.

---

# Current update — frontend F4 deployment and cards

- [x] Wire Streamlit to existing deployment registration, owner-scoped listing, manual baseline append, history, reviewed card comparisons and linked jobs. Use independently reviewed identities; no automatic promotion.
- [x] Candidate vs pinned baseline descriptions (match, potential mismatch, disagreement, insufficient evidence); read-only candidate reference cards via the existing API or offline RepositoryCards. Display missing snapshots/fields and separate value/source differences.
- [x] 8 F4 tests, 8 F2/F3 frontend tests and 89 backend regressions passed. Real RF linked-job replay preserved the original pinned baseline after a manual update. No external calls or changes to classifiers/cards/datasets/backend. See `docs/FRONTEND_F4.md`.
- [ ] F5: authorized real target/judge validation, live successful blank semantics, additional transports if needed. F6: actual Streamlit browser/widget and Windows launch validation (Streamlit unavailable here); F7: end-to-end demonstration. Stage 1, actual LoRA training, thresholds, unknown-family detection and production authentication remain deferred.
- [ ] Review upstream collector routes, 899 Gemma records and 30 changed cards separately. Existing historical card completeness/provenance issues remain.

Older entries below are historical.

---

# Current update — frontend integration F2/F3

- [x] Connect Streamlit to local Stage 2 HTTP job API, typed UI projection, explicit target/judge authorization, job polling/resume and candidate-only presentation. Preserve original app, bridge and launch sources under `frontend/demo_ui/upstream/`.
- [x] Offline replay service uses verified Agentic fixed-panel split (408 traces, 17 identities), same Factory and UI projection, recorded blanks and mock judge; zero external calls. CLI and UI share replay service. Synthetic initial reply cannot be used for LoRA.
- [x] 70 focused tests passed including 8 new frontend bridge/replay tests and real RF worker execution. Streamlit package not available here; interactive widget/rendering verification remains open. Full suite not rerun.
- [ ] F4: deployment registration, append-only manually reviewed baseline history, candidate reference cards, reviewed card differences.
- [ ] F5: real authorized target/judge validation, live successful blank handling, additional provider transports. F6: browser/Streamlit integration and PowerShell launch validation. F7: final demonstration. Stage 1, actual new LoRA training, confidence calibration, production authentication and unknown-family detection remain deferred.
- [ ] Review upstream collector route changes, 899 Gemma records and 30 changed cards separately; no merge yet. See `docs/FRONTEND_INTEGRATION.md`.

Older entries below are historical.

---

# Current update — demo UI source review

- [x] Extract upstream Streamlit UI source under `system/frontend/demo_ui/`, archived tests under `tests/frontend/reference/`. Original non-live tests: 17 passed, 8 deselected; no Streamlit browser test or real API calls.
- [ ] Connect UI to existing Stage 2 job API, CPU replay, deployment history and candidate-card lookup. Replace legacy fit threshold/confirmed statuses, static catalog, replay mixing and direct Agentic calls. See `docs/DEMO_UI_REVIEW.md`.
- [ ] Review branch collector routes, 30 changed card files and 899 new Gemma records; not merged. Stage 1 and LoRA training/threshold calibration remain deferred.

---

# Current update — root repository consolidation

- [x] Consolidate the root release into `system/`, `tests/`, `cards/` plus root README and ignore rules; move collector, research scripts, tests and fixtures; adjust card and onboarding paths and launcher. Preserve registered artifacts, catalog, configuration, backend and immutable raw data byte-for-byte. Remove old root legacy/ and 261 historical derived collector files from the distributed snapshot, retain deferred Stage 1 source and registered artifacts. No changes to the user's actual checkout. See `docs/REPOSITORY_CONSOLIDATION.md` and inventory.
- [x] Core suite: 373 tests passed; original root research tests: 14 passed. Collector dry run, real card family lookup, catalog audit, configuration and CPU Stage 2 replay passed. Real historical Stage 1 parity module is separate and was not rerun. No live judge/target calls or new model training.
- [ ] Next: frontend integration and end-to-end prototype demonstration using the review-only profile. Run authorized live target and judge tests, reconcile collector routes and card metadata, handle successful blank transport semantics, and validate candidate behavior. LoRA actual training/reload remains deferred until suitable compute; Stage 1, production authentication, thresholds and unknown-family detection remain deferred. No automated baseline promotion.

Older entries below are historical and paths may have changed.

---

# Current update — automated evaluation and reviewed publication

- [x] Add `release evaluate/evaluate-run/publish/rollback/history` using existing verified dataset snapshots, Factory and evaluator. Paired fixed-panel comparison, common label vs full cohort coverage, missing candidates count as failures, confusion matrices, hashes and review-only publication.
- [x] Add optional `training run --evaluate-candidates`: evaluate registered RF/LoRA candidates on validation; skip unchanged/unregistered methods; Harness requires explicit judge consent. No event scheduler or automatic activation.
- [x] Actual RF v2 vs v1 validation comparison: 49/51 vs 3/51; common five labels 15/15 vs 3/15. Different query budgets and legacy metadata mismatch; validation used for prompt selection, no independent holdout claim.
- [x] Verify local immutable review profile publication and rollback, preserve prior artifact versions; explicit worker restart selects chosen profile. 122 focused tests passed including temporary real RF training/evaluation.
- [ ] Real LoRA checkpoint/GPU or CPU validation and real judge/provider evaluation remain pending. Harness mock/partial evidence cannot publish; current release comparator fixed-panel only, independent/unseen-prompt and unknown-family evaluation still needed.
- [ ] Optional reviewed dataset trigger / CI; no automatic test tuning or automatic publication. Final repository consolidation (`system/`, `tests/`, `cards/`) and frontend integration/prototype demonstration next. Audit legacy dependencies before removing, preserve raw and active artifacts/fixtures. Stage 1, production auth, thresholds deferred.

Older entries below are historical; this update takes precedence.

---

# Current update — model and family onboarding

- [x] Add canonical identity onboarding (`onboard-model plan/register/draft-cards/publish-cards/status`), explicit new-family permission, disabled collector entry, draft isolation, existing card checker and family aggregation reuse, declared Stage 2 artifact coverage.
- [x] Audit supplied sibling snapshot: 17 identities / six families; nine matching collector routes, six missing, two placeholder mismatches; 44 existing domain cards lack researched_by and 24 are absent. No existing card or route was rewritten.
- [x] Validate temporary seventh-family registration, raw dataset eligibility, unchanged old panel, draft gate and real card library family lookup. 108 focused tests passed; no actual new model registered in shipped catalog.
- [ ] Reconcile root collector routes against verified IDs; fill actual researcher provenance and missing domain cards/licences. User/team must confirm sources and permissions. Existing root card library can still expose historical incomplete cards; audit and correct them separately.
- [ ] Model collection and retraining: collect comparable probes/personas for old + new identities, register approved dataset/split, run RF/Harness and LoRA when compute available; evaluate and review candidates. New transports require explicit implementation.
- [ ] Automated evaluation/publication and optional dataset-approval trigger; then consolidate repository layout and complete frontend prototype demonstration.
- [ ] Live provider/judge validation, explicit successful blank semantics, LoRA real checkpoint and arbitrary-prompt evaluation pending. Stage 1, production auth, confidence thresholds and unknown-family detection deferred.

Older entries below are historical; this update takes precedence.

---

# Current update — Stage 2 review-only live integration

- [x] Add separate opt-in `live_stage2_review` API/queue mode, config-driven Factory worker, Harness v2 with deterministic abstaining mock judge, real RF v2, six-probe shared cache, explicit LoRA unavailable state, typed candidate results and agreement; Stage 1 stays off.
- [x] Add separately consented optional external judge route using trusted Harness config and worker-only credential. Unconfigured consent fails before target calls. Actual live judge/provider testing remains pending.
- [x] CPU replay of actual stored probe trace through RF v2; new backend tests, OpenAPI, PowerShell demo guide. See `docs/BACKEND_STAGE2_REVIEW.md`.
- [ ] LoRA operational validation: CPU smoke or remote GPU (no local NVIDIA required); actual fine-tuning, checkpoint reload, pinned revision, class mapping and held-out evaluation. Then configure the new artifact in the live profile.
- [ ] Run authorized real target and judge smoke tests, handle explicit live blank/refusal semantics, confirm judge model availability and dependencies, validate costs and error paths. Prototype remains localhost-only.
- [ ] Model/family onboarding, automatic publication/evaluation and repository consolidation. No new removals.
- [ ] Stage 1, production authentication, calibrated acceptance/unknown-family detection remain deferred. No confirmed automatic identity or baseline promotion.

Older entries below are historical; current status takes precedence.

---

# Current update — Harness reference builder; Stage 1 deferred

- [x] Implement and register `harness/v2` from the approved fixed panel: 17 models, 816 training-only reference records, 28 blanks; no new card snapshot, no fitted weights, no judge calls during build.
- [x] Support exact reference-content reuse (`skipped_unchanged`), catalog-driven identities, successful blank observations, review-only acceptance, and bounded replay tool.
- [x] Defer Stage 1 training and keep it OFF in all new prototype configs. Preserve historical code/artifacts and tests; do not schedule its implementation before Stage 2 is functional.
- [ ] Run controlled real Harness judge replay and evaluate candidate accuracy; three-case mock validation passed, full 51-case mock replay timed out; no accuracy claim.
- [ ] Run LoRA GPU smoke test using pinned base revision and evaluate the trained artifact.
- [ ] Connect live HTTP worker to config-driven LoRA → Harness → RF (Stage 1 off), add real judge and authoritative card retrieval only for approved identities; retain conservative review-only behavior pending acceptance validation.
- [ ] Model and family onboarding, evaluation/publication and repository consolidation (no further unapproved removals).
- [ ] Production authentication and confidence threshold / unknown-family calibration deferred for the prototype.

Older entries below document prior milestones and may contain superseded status descriptions.

---

# Automated LoRA training — November 26, 2026 (current)

- [x] Implement notebook-derived LoRA strategy in existing orchestrator, shared blank preprocessing, balanced class/prompt data, pinned split provenance, sorted label mapping, manifest and validation output, optional candidate registration.
- [x] Preview actual six-probe dataset: 1,224 train / 306 validation rows, 17 identities, 42 / 17 blanks. Add separate frozen test evaluation using existing Factory. Synthetic lifecycle tests only; no actual HF training.
- [ ] Supply actual 40-character base commit, run GPU smoke and full training, validate exported head/reload parity, freeze dependencies and evaluate candidate. Existing v2 remains provisional. New candidate remains review-only.
- [ ] Broader common prompt coverage and independent persona/prompt/unknown-family evaluation. Fixed six-probe response-level results are not equivalent to multi-query RF trace-level results. Live arbitrary prompts require separate evaluation.
- [ ] Harness reference builder, Stage 1 training, live worker integration, model/family onboarding, CI and repository consolidation. No additional deletion. Production authentication and confidence thresholds deferred.

---

# Multi-probe RF and teammate intake — November 26, 2026 (current)

- [x] Reviewed three teammate repositories; LoRA source-only notebooks extracted, no new checkpoint; Agentic runtime and cards match existing pinned Harness v1, no duplicated runtime. See `docs/TEAM_BRANCH_REVIEW.md`.
- [x] Registered Agentic raw snapshot (17 identities), complete six-probe fixed panel; explicit disjoint-persona split, blanks retained, failed retries excluded. Old dataset/version kept.
- [x] Implemented automatic RF training in orchestrator, validation-only greedy probe selection, shared text-only multi-probe feature ABI, review-only Factory adapter and separate held-out evaluation. Five-probe v2 registered but not activated. Test 94/102 candidates; see `docs/RF_MULTI_PROMPT.md`.
- [ ] Collect wider balanced prompt pool and additional persona/configuration groups; independently evaluate unknown families, same-family mistakes and generalization. No calibrated thresholds yet. Do not select on test.
- [ ] LoRA: convert supplied notebook recipe to automated training strategy, pin base revision, confirm checkpoint mapping, implement blank parity, export actual weights; Harness: reference-builder with known-set update, data partitions, card mappings, blank policy and actual judge validation. Both not yet integrated as trainers.
- [ ] Prototype live worker still uses mock Harness only; connect config-driven classifiers including multi-probe RF, provide explicit completed-blank semantics from live providers, verify reused probe cache and actual live end-to-end. No production authentication or threshold work activated.
- [ ] Review overlaps (246 RF test rows in pinned Harness references), privacy/licence and new dataset storage before publishing. Maintain separate known-prompt/persona protocol versus general unseen-prompt protocol. No additional cleanup performed.

---

# Training orchestration foundation — November 26, 2026 (current status)

- [x] Refine onboarding: blank no-error responses retained, recorded errors excluded; old split policy remains reproducible. New example split has 9,634 eligible rows, 83 excluded; 17 model IDs in every eligible partition. New test still overlaps Harness v1 by 270 record IDs.
- [x] Add `inspect` and optional verified local split hash binding to classifier templates/provenance. Existing artifact manifests unchanged.
- [x] Implement local training plan/run/history, one method or batch, pinned data/split provenance, input-integrity checks, candidate validation/optional registration, no automatic activation. All four actual trainer implementations remain unavailable; synthetic tests only.
- [ ] Integrate RF trainer from finalized code (feature ABI, null/blank handling, parity and validation).
- [ ] Implement Harness reference builder with separate complete probe/session protocol and skip refresh when data is unchanged; validate actual judge.
- [ ] Integrate LoRA trainer (pinned base revision, labels, preprocessing, GPU/dependencies) and generalize Stage 1 training/adapter when team specifications arrive.
- [ ] Add automatic run trigger after reviewed data approval, relevant-data change detection, reproducible run environments, unified validation/test execution, publication/rollback, and CI. Current explicit batch command is not an event scheduler.
- [ ] **Legacy cleanup:** apply checked Jev removal to real repo; review active research uses before applying four derived-data groups; keep all raw, pinned artifact dependencies and test fixtures. See `docs/LEGACY_CLEANUP.md`. Future folder migration into system/tests/cards still pending.
- [ ] Model/family onboarding using authoritative sibling cards/catalog and collector; no further unapproved removals.
- [ ] Prototype demo: wire real selected artifacts and judge to the live worker and run end-to-end inference/evaluation. Do not promote unconfirmed identities. Production authentication, operational hardening and threshold calibration deferred; local-only demo.

Older milestone notes below are historical; the current entries supersede conflicting eligibility, cleanup and training status statements.

---

# Dataset onboarding — prototype (November 26, 2026)

- [x] Add offline validate/register/split/audit/export CLI; immutable raw files,
  canonical IDs, SHA-256 manifests, duplicate/error/blank diagnostics, deterministic
  prompt-group allocations, coverage checks and record-reference splits.
- [x] Test on the existing 20 files (9,717 records); 8,869 structurally eligible,
  848 excluded. Preserve raw manifest and all raw bytes. Generate an illustrative
  four-way split and audit overlap with pinned Harness v1.
- [ ] ML team: reconcile actual prompt definitions/aliases, historical training and
  reference overlap (795 shared record IDs with Harness v1; 393 in candidate test),
  paired probe completeness, rare-class coverage and unknown-family cohorts before
  treating a split as an independent benchmark. Candidate splits are not approved.
- [ ] Review privacy/licensing and decide retention/storage before publishing raw data.
- [ ] Extend classifier provenance verification to exact split membership and
  split/export hashes; automatic training and artifact promotion remain deferred.
- [ ] Model and family card onboarding, real inference integration and CI remain
  open. Production authentication and confidence calibration deferred by team choice.
  No further legacy cleanup approved.

---

# Classifier onboarding — prototype (November 26, 2026)

- [x] Add manifest templates, full payload inventory/checksums, canonical model IDs,
  provenance validation and adapter-specific static checks using the current registry.
- [x] Register trusted candidates under new artifact IDs; create separate evaluation YAML,
  preserve existing artifacts and production config. No further legacy cleanup.
- [ ] Obtain actual retrained bundles and their dataset/split manifests, code revisions,
  dependency versions and evaluation evidence; run real parity/holdout evaluations.
- [ ] Upgrade Stage 1 adapter for the intended six families (currently four Gemini/Llama
  identities); upgrade RF/LoRA/Harness adapters when submitted contracts change.
- [ ] Integrate approved real config-driven classifiers into the live backend worker.
  Current worker is Harness-only with mock judge; registering new weights does not
  change that behavior. Authentication expansion deferred for prototype.
- [ ] Confidence/unknown-family acceptance calibration deferred, not solved by onboarding.
  New LoRA and RF candidates must be review-only. No automatic activation or baseline promotion.
- [ ] Model/catalog + card onboarding and automated retraining remain separate future
  work. Dataset ingestion/split tooling is now implemented below. Local dataset hash
  check is not proof of split membership.
- [ ] Team review before loading joblib or executing submitted Harness sources. Local tool
  does not provide a sandbox, signature verification, or crash-safe distributed publishing.

---

# Dataset update — November 26, 2026

- [x] Stage the exact new `raw.zip` as `datasets/collector_raw/2026-11-26/`, preserving bytes and providing file checksums and record counts. All 17 IDs already exist in the catalog.
- [ ] **ML team:** Review 83 collection errors and 765 blank responses without recorded errors (631 in Qwen3.5 9B fingerprint data); define preprocessing and observable-response handling. Confirm missing Gemini 3.1 Pro `fingerprint_v0` and completeness of paired probe sessions.
- [ ] Freeze leakage-checked train/calibration/test cohorts, prompt/persona definitions, licenses and provenance; do not automatically merge raw data into historical evaluation or Harness references.
- [ ] Publish new trained artifacts and Harness reference versions with checksums, label/feature contracts, dataset manifest hash, calibrated unknown rejection, and regression reports before switching configuration. Existing artifacts remain unchanged.
- [ ] Review dataset privacy and redistribution rights before committing raw records to GitHub; decide appropriate data storage.

---

# M6 — Deployment-linked jobs (November 25, 2026)

- [x] Owner-validate an optional `deployment_id` on live job submission; resolve routing target from the reviewed deployment, reject conflicting target metadata, and return 404 for cross-user access.
- [x] Pin the reviewed baseline **revision at submission time** and store the associated reference with the encrypted job; no automatic promotion of candidates.
- [x] Add `GET /api/v1/deployments/{id}/jobs` and a typed `result.ui_result` response with conservative identification/card/change states.
- [x] Add additive SQLite migration and tests covering old unlinked jobs, reviewer changes during queueing, fake target calls, and owner isolation.
- [ ] **Backend M7:** Use vetted production authentication, managed secrets/credentials, data privacy and user quota policies before remote frontend launch. Saved personalization API keys are not implemented.
- [ ] **ML/backend:** After ML approval, introduce accepted identities into the UI summary with validated open-set rejection; never auto-promote a candidate into reviewed baseline history.
- [ ] **Stage 1 live jobs:** Support optional verification with a known supported baseline ID (currently HTTP 409 even for linked jobs).
- [ ] **Deployment connection setup:** Create durable, authenticated connection metadata and safe per-job key retrieval or delegated credentials; the current UI submits a key for each job.
- [ ] **Operations:** Add robust migrations, cancellations, timeouts/heartbeats, retention, rate limits, and card lookup for accepted current identities.

---

# Backend Milestone 4 — implemented, LOCAL ONLY (November 19, 2026)

- [x] Implement local high-entropy bearer token authentication for live jobs; user ID derived server-side, authenticated job ownership enforced; only token SHA-256 digests stored in `.local/dev_users.json`.
- [x] Implement separate authenticated `POST/GET /api/v1/fingerprint/live-jobs` and a separate worker `--kind live`; original mock jobs remain for offline learning.
- [x] Keep the per-analysis OpenAI key **out of SQLite**: a temporary Fernet-encrypted local vault file, deleted on normal success/failure, with expiry cleanup. Encrypt queued prompt/metadata and completed result in SQLite.
- [x] Disable the unauthenticated legacy synchronous live endpoint by default; opt-in flag only for localhost learning.
- [x] Add isolated fake-provider tests for 7 target requests, cross-user access, privacy, expiry, worker error handling, concurrent claims and process isolation. **Evidence:** `tests/test_backend_live_jobs.py`, `docs/BACKEND_MILESTONE4.md`.
- [ ] **Production identity and transport:** Replace dev bearer tokens with a trusted account/OIDC service, TLS, audit logs, rate limiting, token revocation/expiry, ownership checks for all routes, tenant isolation and restrictive CORS.
- [ ] **Managed key/secret infrastructure:** Local `.local/dev_job.key` coexists with encrypted data and is NOT a production protection boundary. Replace with managed secrets/KMS, separate keys and rotation, secure storage permissions and background TTL cleanup.
- [ ] **Worker robustness:** Implement leases/heartbeats, stuck-worker recovery, cancellation, a privacy retention policy, idempotency controls and provider cost ceilings. Current stale expiry may mark very slow but legitimate jobs abandoned; do not retry billable requests automatically.
- [ ] **Real provider smoke test:** No genuine billable OpenAI calls made in automated tests; confirm model routing, timeouts and seven-query behavior with a test account before deploying.
- [ ] **Real Harness judge and approved acceptance policies:** Still mocked in backend; no verified model identity, trusted model card or change declaration yet.

---

## Backend Milestone 2 — next work and known limitations

- [x] Add local, per-analysis OpenAI Responses API **target** adapter: fixed HTTPS endpoint, safe key handling in memory, bounded output, no retries, sanitized errors and fake-provider tests. See `docs/BACKEND_MILESTONE2.md`. This is not production authentication.
- [ ] Run a controlled **real** OpenAI target API smoke test with a development key and a supported API model; verify seven provider calls, measured latency, token cost and source output. No paid/API calls were made during automated tests.
- [ ] Design and implement authenticated users and per-user authorization before hosting the API publicly. Use HTTPS end-to-end, redacted request logging, quotas/rate limits, CSRF strategy (for any cookie sessions), and narrow CORS policy.
- [ ] Design a safe strategy for keys entered in personalization: server-side encryption/managed secrets, access controls, key rotation and deletion; avoid persistent browser localStorage. The current `/analyze/live` keeps keys only for its synchronous request.
- [ ] Move synchronous analyses to durable jobs/workers before live multi-user operation: bounded probe budgets, retry/cancellation policy, provider errors and auditability without storing secret contents.
- [ ] Add further providers only after the first one is verified. Provider and target deployment must be selected for API routing, never treated as ground truth for classification.
- [ ] Integrate real judge under explicit data-transfer consent. Current live route uses **mock judge** and cannot claim a confirmed fingerprint or validated card/change comparison.

# TBD — Release blockers and integration work

**Last updated: November 19, 2026 — Backend M4.** This is the active backlog for the `system/` GitHub subdirectory. Keep this file updated with owner, date, validation evidence and published artifact IDs. Previous milestone backlog is archived in [`docs/IMPLEMENTATION_TBD_HISTORY.md`](docs/IMPLEMENTATION_TBD_HISTORY.md). **Do not place credentials or private responses in Git.**

## Backend Milestone 1 — implemented (mock only)

- [x] FastAPI prototype `POST /api/v1/analyze`, `GET /health`, and `GET /api/v1/capabilities` with strict Pydantic request validation and **redacted 422 errors**. **Evidence:** `tests/test_backend_api.py`.
- [x] One prompt goes through real `PromptAnalysisService`, `CallableTargetClient`, and six **versioned Harness v1 prompts**, with a synthetic target and injected mock judge. No genuine identity result is claimed. **Evidence:** `docs/BACKEND_MILESTONE1.md`.
- [x] Dependency injection allows HTTP tests to swap the service without loading LoRA/RF or contacting any provider.

**Still open:** Real user API-key support, provider routing, authentication, background jobs, cards, confirmed history, and ML validation. Do not confuse the synchronous mock endpoint with a deployed service.

## Backend Milestone 3 — implemented (local mock queue only)

- [x] Persist mock analysis jobs in SQLite (`backend/jobs/store.py`) with
  `queued → running → completed/failed` states and atomic multi-worker claims.
- [x] Expose `POST /api/v1/fingerprint/jobs` and
  `GET /api/v1/fingerprint/jobs/{job_id}` in FastAPI, with strict input validation
  and generic error codes. Worker runs in a **separate process**, not an HTTP request.
- [x] Add `backend/worker.py` CLI (Git Bash compatible), tests of concurrent
  claims/restart persistence, and root-local ignored DB files.
- [x] Preserve the existing synchronous M1 mock and M2 live OpenAI-target routes.
- [ ] **Authentication and job ownership:** anyone knowing a job ID can access
  it in this prototype; do not expose to the network. Implement user scoping,
  authorization checks, audit logging and rate quotas before deployment.
- [ ] **Secure live-worker credential handoff:** current jobs REJECT API keys.
  For live jobs use a vetted encrypted, TTL-limited secret store or ephemeral
  broker, per-job access controls, and deletion on completion/timeout; NEVER
  place raw keys in SQLite/queue/result/logs. Decide user's key vs separate
  server judge credential and obtain data-transfer consent.
- [ ] **Privacy and retention:** prompts are stored in plaintext in a local
  SQLite job until completion. Clearing `request_json` does NOT erase WAL,
  backups or filesystem copies. Define encryption, retention/delete policy,
  access controls and record redaction before real users.
- [ ] **Worker recovery and reliability:** detect stuck `running` jobs after
  crashes; design leases/heartbeats, safe retry/idempotency, cancellation and
  timeouts. Avoid double-billing upstream providers during retries.
- [ ] **Production storage/queue:** evaluate Postgres + Redis/RQ/Celery or a
  managed queue when authenticated multi-instance deployment is required.

## Completed in this package

- [x] Imported real user-supplied `my_lora_adapter.zip` into **`models/lora/v2/`** with file hashes, adapter metadata, and a five-class `score.weight` head. **Important:** File/hash readiness ≠ real checkpoint inference or calibrated acceptance.
- [x] Preserved the old `lora/v1` metadata-only artifact, registered both versions and selected `lora/v2` in production/evaluation YAML.
- [x] Kept Stage 1 **off by default**, enabled only upon explicit opt-in with an expected identity.
- [x] Added `fingerprinting/workflow.py` for **one user prompt** → initial target reply → on-demand fingerprinting probes → pipeline → optional card and prior-model comparison; tests are synthetic and never use a user's key.
- [x] Updated root-level documentation and UI/backend contracts for prompt-only analysis and a separate secure user connection setup.

## P0 — Must finish before trusted live results

- [ ] **Confirm LoRA v2 label order** against the teammate's training notebook/checkpoint metadata. The checkpoint contains a `score.weight` matrix of shape `[5, 896]` but no mapping to five canonical LLM IDs. Current manifest uses a **provisional** mapping inherited from a different (1.5B) experiment, and the adapter deliberately suppresses named model candidates until this is confirmed. Compare actual model outputs on labeled known cases and update via a new release once confirmed. **Owner:** LoRA teammate. **Evidence:** signed label mapping and deterministic sample/score parity.
- [ ] **Pin actual LoRA base model revision.** The uploaded PEFT JSON identifies `Qwen/Qwen2.5-0.5B`, rank `16`, alpha `32`; it does not record the 40-character Hugging Face training commit. The v2 manifest temporarily uses `base_model_revision: main` for experimental loading. Replace with the training commit, freeze Python/Transformers/PEFT versions, and retest. **Owner:** LoRA teammate.
- [ ] **Run the actual LoRA v2 checkpoint.** The bundled tests validate weights, checksums and adapter wiring without loading Qwen weights. Install `requirements-lora.txt`, provision GPU/memory and the base model, run notebook-parity tests and publish a validation report. **Owner:** ML integration.
- [ ] **Calibrate LoRA unknown-model rejection.** Current `review_only` mode produces candidates only; held-out known/unknown model examples and per-class acceptance metrics are required before it can confirm identities. **Owner:** ML evaluation.
- [ ] **Calibrate Random Forest unknown-model rejection.** RF v1 is also review-only, so it cannot confirm final model changes. Train thresholds on validation data disjoint from the final holdout, measure unknown false acceptances and coverage. **Owner:** ML evaluation.
- [ ] **Validate live Harness judge calls** using an approved provider, API credentials from a server environment, and known/replayed probes. Mock judge is plumbing-only. Track privacy authorization, API cost, timeout, response repeatability and judge version. **Owner:** Harness/backend.
- [ ] **Integrate an authoritative model-card resolver.** `cards.enabled: false` remains the safe default. Implement `CardResolver.resolve()` for accepted canonical IDs, include source/version/domain, and handle missing/unknown cards. Existing Harness references/cards must be reconciled against your team's model-card storage. **Owner:** Cards/backend.
- [ ] **Define previous confirmed baseline history and change semantics.** A fresh prompt alone cannot reveal what *changed*. Store previous confirmed model ID, card snapshot, timestamp, deployment ID and card schema/version **outside** the inference package. The workflow returns `no_baseline`/`not_comparable` when data is missing. Reject unconfirmed candidates as baselines; approve comparisons only for same deployment/domain. **Owner:** Backend/product.
- [ ] **Implement authorized provider-specific `TargetClient` connections** that query the target model from the user's key and stored service/endpoint/model selection. The key cannot by itself determine which model to call. The initial user prompt and six Harness probes must run on the same authorized target deployment/session. **Owner:** Backend.

## P1 — UI/backend delivery

- [ ] **Build the production authenticated HTTP async-job service** implementing connection/job/cards/history routes in [`docs/BACKEND_INTEGRATION.md`](docs/BACKEND_INTEGRATION.md). Local mock jobs exist in M3, but the live provider path remains synchronous and neither route is production-ready. **Owner:** Backend.
- [ ] **Implement a single user API-key input workflow** (per-analysis ephemeral key first, optional saved personalization later): provider/endpoint/model selection, TLS, auth, no request/response logging of key material, secure worker handoff, quotas and allowlisting. The M1 mock endpoint deliberately REJECTS API-key fields. **Owner:** Backend/security.
- [ ] **Create the prompt-only UI** according to [`docs/UI_INTEGRATION.md`](docs/UI_INTEGRATION.md): one prompt box; connected AI indicator; optional advanced Stage 1 toggle; async progress; accepted vs candidate status; card and change diff only when backed by data. **Owner:** UI.
- [ ] **Extend M3 background processing to real provider jobs** for long probe/judge/model operations with timeouts, retries, rate/cost limits, cancellation, status polling/SSE, audit trail, error sanitization, private-data handling and user-scoped authorization. **Owner:** Backend/operations.
- [ ] **End-to-end test with a real user-authorized deployment:** send one prompt, receive initial reply, collect exactly required probes, run identity classification, resolve card and compare saved baseline. Test missing card, no baseline, invalid connection, wrong provider, rejected candidate, cost/timeout and unavailable judge. **Owner:** UI + backend + ML.

## P1 — Scientific validity and reproducibility

- [ ] **Create a common frozen held-out cohort** for all methods with prompt-group, persona, deployment, model-family and unknown-model splits; avoid leakage into LoRA training, RF training, Harness reference data or thresholds. Historical LoRA (67.6%) and RF (93.18%) results are not directly comparable.
- [ ] **Investigate Stage 1 false verifications:** a falsely accepted expected identity prevents Stage 2 from running. Report cross-family and within-family misses, not only overall accuracy. Stage 1 only recognizes four target IDs.
- [ ] **Assess RF shift and metadata leakage:** its 52-feature contract includes prompt ID, output tokens and latency, which may differ when a user queries the backend through another provider/runtime.
- [ ] **Freeze compatible inference environments:** Stage 1 `.joblib` files were saved with scikit-learn 1.6.1 while RF was rebuilt with 1.8.0. Validate compatibility or isolate runtimes, then record reproducibility hashes.
- [ ] **Validate full live LoRA → Harness → RF** after all blockers, with acceptance coverage, drift detection, unknown-model false acceptance, query cost and latency; don't interpret mock or review-only scores as real end-to-end identification accuracy.

## P2 — Further development

- [ ] **Onboard new models and datasets** (separate future milestone): model/catalog registration, cards, dataset validation, retraining, per-model RF OVR vs multiclass decisions, immutable artifact promotion and rollback.
- [ ] **Integrate CI and package publishing** with light tests by default, offline integration tests gated by artifact availability, and external API tests opt-in only. Decide whether large model files belong in Git LFS or artifact releases.

## Current status in one paragraph

The Stage 1, Harness and RF software adapters are integrated. LoRA **weights are now present and checksummed** as `lora/v2`, but class mapping, base training commit and inference parity remain unverified. All identity methods except the unvalidated live Harness judge currently lack an approved acceptance policy. A backend-neutral **prompt-first workflow**, synchronous mock/OpenAI-target HTTP endpoints, and **local SQLite-backed mock jobs** exist and are tested; **production auth/worker key handoff, real async jobs, card retrieval and historical change detection storage** must be built by the backend team. Until then, show `needs_review`, missing-card and no-baseline states honestly rather than claiming a verified model change.

## Backend Milestone 5 — cards/history integration (Nov 19, 2026)

- [x] Add owner-scoped SQLite monitored deployments and **append-only manually reviewed** baseline history, storing full card snapshots and deterministic SHA-256 digests. Tests: `tests/test_backend_history.py`.
- [x] Expose the team's **existing root `cards/cardlib.py`** through authenticated read-only HTTP without copying/redefining the card data. Cards remain `unavailable` when the sibling repository `cards/` folder isn't present.
- [x] Compare two latest reviewed baseline identities and card snapshots, field by domain/field ID, and derive within-family versus cross-family changes using the canonical catalog.
- [x] Add `system/CLEANUP_REVIEW.md` with **no removals performed**, listing each proposed cleanup, its purpose, overlap evidence, and required owner approval.
- [ ] Link authorized live analysis jobs to a monitored deployment, validate provider/routing identity, and carry the prior approved baseline to workers when Stage 1 is explicitly enabled. Current M4 worker still refuses Stage 1.
- [ ] Allow only independently verified, validated accepted ML results to propose review of a new baseline. **Never auto-promote** `needs_review`, closed-set candidates, or mock-judge outputs.
- [ ] Build production-grade authenticated user management and encrypted history persistence with retention/deletion rules and audit logs. M5 SQLite history contains plaintext card snapshots, routing metadata, deployment labels and notes; local-only.
- [ ] Integrate a real Harness judge, calibrated LoRA/RF rejection policies, and unknown-family detection before claiming the end-to-end pipeline can confirm model swaps.
- [ ] Get explicit per-item approval before cleanup actions in `CLEANUP_REVIEW.md`; the out-of-date uploaded `system/` folder was ignored as requested.

## Approved cleanup status — November 22, 2026

- [x] **C1 Stage 1 research-script deduplication:** Removed only the 17 byte-identical `system/reference_stage1/scripts/*.py` copies. Retained original repository-root `scripts/*.py`, all Stage 1 classifiers, thresholds, versioned artifact manifests, and the opt-in Stage 1 feature. Updated original-script parity test to use root scripts when present. After overlay extraction, run the checked `system/tools/apply_c1_cleanup.py --apply` migration to remove stale copies from your working tree. Historical release-manifest provenance is intentionally unmodified; see `docs/CLEANUP_C1_MIGRATION.md`.
- [ ] **C2–C8 remain unapproved and unchanged.** Do not delete Harness card snapshots, research tests, Jev code, requirements, card tools, collector, or legacy HTTP endpoints without new, separate approval.

## F5 live smoke follow-up — Gemini 3.1 Pro

- [x] User confirmed single short live Google diagnostic returns HTTP 200 / STOP.
- [ ] Full live Google job: initial response rejected as incomplete; exact original finish reason unknown. Test the narrow Gemini 3.1 Pro reasoning profile (8192 tokens, LOW thinking, 60s HTTPX timeout) with the same prompt via the one-request diagnostic, then mock-judge full job. See `docs/GEMINI_LIVE_SMOKE.md`. Sixteen focused mock-transport tests passed; no full live validation yet. Larger cap and thinking setting may affect accuracy and cost; do not treat this as independent classifier evaluation.

## Current priority — chat-first F6 (supersedes earlier frontend priorities)

- [x] User live Google Gemini 3.1 Pro target + RF v2: complete seven-query jobs, correct top-1 candidate twice (0.29 and 0.36); no confirmed identity. Real Google Harness enabled returned abstention. Three-case recorded live Harness smoke: two correct candidates, one error; no acceptance.
- [x] F5.3: structured, sanitized Harness diagnostics in UI result and recorded evaluator; unchanged pinned rules. Actual abstention/error reproduction remains open.
- [x] F6.1 implementation: chat-first prompt/reply + pinned expected card, potential mismatch cards and field diff, expandable evidence; offline match/mismatch demo. Preserve reply through probe-level failures, explicit chat retention opt-in, no baseline auto-update. Existing legacy jobs remain readable but no historical reply recovery.
- [ ] Local browser launch and user-authorized actual chat match/mismatch tests. Validate real judge diagnostics; additional target providers and deployment-linked live smoke. No accuracy claims from smoke runs.
- [ ] F6.2 optional research report dashboard and F6.3 read-only registry interface after primary workflow validation; F7 demo. Streaming responses, conversational context, retention/deletion and production auth not implemented. Stage 1, LoRA training, calibration and unknown-family detection remain deferred.

## Current priority — conversational F6 follow-up

- [x] Bounded multi-turn context in initial target requests only (four pairs / 24,000 characters); stateless fixed probes unchanged. Session-scoped context reset, new conversation and previous turn card review.
- [x] Encrypted progressive initial reply + pinned expected card through owner-scoped polling; retain answer on later unexpected analysis failure. Completed reply, not token streaming. Existing chat result remains authoritative at completion. No new API requests.
- [x] 112 focused test executions passed, including six new distinct tests. No live requests, browser run or full historical suite. Existing source-pinned release evidence may need regeneration.
- [ ] Run local two-message UI acceptance (see docs/CHAT_CONVERSATION_F6.md), verify pending answer/card and final comparison. Validate mismatch with a deliberately different expectation, real Harness diagnostics, and deployment-linked/multiple-target behavior. Token streaming, retention/deletion policy and production auth still open.
- [ ] After primary workflow acceptance, add read-only research visualization dashboard and registry page; prepare F7 demonstration. Stage 1, LoRA training, calibration and unknown-family recognition remain deferred.

## F6.3 — settings, profile selection and model registry
- Implemented: per-job allowlisted RF/Harness V2/V3 profiles, pinned config/manifest metadata, worker-side validation, separate Settings, native theme colors, read-only registry plus opt-in local reviewed model registration and single-model collection plan export.
- Pending: Windows and browser verification in both themes; actual provider/real judge tests; verify registration using a genuine new model; end-to-end custom-model collection, candidate training and reviewed release. Registered models are not automatically learned. Add reviewed profiles explicitly when future classifier releases are approved; no arbitrary HTTP artifact loading.
- Next application milestone F7: polish, end-to-end demonstration and backlog consolidation. Research: evaluate actual Harness V3 against matched cohort using `evaluate_open_set.py` with explicit consent/case budget, then compare and improve unseen rejection using model-disjoint validation; preserve fresh unseen holdout. Continue LoRA validation and expanded query selection. No automatic activation or paid background collection.

# F6.2 — Read-only research dashboard

## Goal and scope

The existing Streamlit application now includes a fourth navigation option, **Research dashboard**. The ordinary chatbot, offline demonstration, monitored deployments, backend and inference configurations are unchanged. This is a local research prototype, not an externally exposed administrative service. Only trusted team-generated research reports should be placed in `system/reports/`.

The dashboard reads existing report files on page rerun. No model loading, target or judge calls, training, artifact publishing, or baseline updates occur in its report-loading path. The optional live-job inspector uses the existing authenticated localhost GET endpoint, and never submits or retries a job. No new dependencies are required beyond the existing integrated/backend/frontend requirements (including pandas, PyYAML and Streamlit).

## Launch

From the repository root in PowerShell:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Select **Research dashboard** in the sidebar. Historical reports need neither the API server nor the worker nor a bearer token. To inspect a previously created live Stage 2 job, start the existing local API with the same database/key as before, enter the local bearer token and existing job ID, and explicitly press **Read existing job diagnostics**. The worker need not run to inspect a completed job. This is one owner-scoped read; do not submit secrets to the dashboard or share the token.

## Sections and source contracts

| Section | Supported evidence |
|---|---|
| Evaluation and models | Panel evaluation (`test_metrics`, `selected_panel`); historical evaluation metrics; Stage 1 study and RF export diagnostics. Per-model precision, recall, F1, support and correct counts from valid labeled confusion matrices; row-normalized or count heatmap; current-catalog family recall when mappings exist. |
| Query optimization | Greedy selection (`algorithm=greedy_forward_selection`); every recorded candidate and round, objective and selected order. Panel evaluation includes frozen prefix test/validation performance and selected budget. |
| Release comparisons | `stage2_release_evidence_v1` paired evidence, full and common-label cohorts, per-version counts, coverage, errors, recorded manifests and matrices. No arbitrary cross-report leaderboard. |
| Dataset provenance | Dataset eligibility audits and reference overlap counts by partition. Shows recorded hashes and independent-holdout status where available. |
| Diagnostics | Stored replay and Harness validation, plus an optional explicit owner-authenticated live job read. Projects method/artifact/status/candidate/raw score/score type/probe counts and total worker elapsed time when available. No chat text, cards, raw judge diagnostics, or credentials displayed or cached by the research page. The existing job API may return these fields transiently before projection. |
| Experiment history | Inventory and individual views of recognized reports, including training and experiment summaries. |

The default configured live-review profile is read from YAML, not inferred from report metrics. It is **not** a statement about the running worker. The currently supplied F6.1 profile selects Harness v2 and RF v2; Stage 1 is disabled. The real Harness judge still needs separate authorization and configuration. LoRA is not selected.

## Adding new evaluations

Use the existing training/evaluation/release CLI; do not write ad hoc fabricated metrics. Store the resulting trusted JSON beneath `system/reports/` using a new report path. Refresh or change a widget to rerun the dashboard. Existing recognized schemas are discovered regardless of filename, including different artifact versions. Unsupported, missing, malformed or oversized reports are listed instead of interpreted as accuracy. The reader considers up to 500 JSON files and a 20 MiB per-file limit. Symlinked files or files resolving outside the reports directory are rejected. New schemas need explicit adapter/projection work and tests. The report view is not a cryptographic integrity validator or a release approval gate.

## Interpretation rules

- RF v2 stored held-out panel results: 94/102 candidate matches, 92.16% candidate accuracy, 99.02% family accuracy, macro F1 0.9111; zero accepted identities. The matrix shows candidate predictions, not confirmed model identity.
- Models with small sample counts are explicitly shown; six traces for a model cannot establish live performance. Missing candidates count against recall, and undefined rates are shown as unavailable. `__no_prediction__` is a matrix axis, not an actual model. Family aggregation uses the current catalog and is suppressed if historical labels are not mapped.
- Recorded panel experiment used known fixed prompts and reconstructed traces with unseen persona IDs; independent holdout and unknown families were not certified/evaluated. Frozen prefixes and greedy rounds are offline evidence, not adaptive runtime query selection. Do not select hyperparameters on the test results.
- Paired comparisons are only within a single stored comparison report. In the existing RF v2 vs v1 report, full cohort is 51 cases, shared-label cohort 15; input evidence budgets differ and validation informed selection. It is not a fresh publication approval or independent live test.
- Mock/incomplete evaluations are diagnostic-only; no mock accuracy claims. Raw RF scores and judge scores are not calibrated probabilities or measured accuracy; live job inspection contains no independently established true labels. A worker elapsed time includes the whole job, not only classifier inference.
- No automatic training, live monitoring/aggregation, threshold changes, artifact activation, or data collection. Continuous improvement remains a separate workstream dependent on reviewed evidence and teammates' updated classifiers.

## Verification

```powershell
python -B -m unittest tests.core.test_research_dashboard -v
python -B -m unittest tests.core.test_chat_conversation tests.core.test_chat_first tests.core.test_backend_live_jobs tests.core.test_frontend_f5 tests.core.test_backend_deployment_jobs tests.core.test_stage2_isolation tests.core.test_frontend_deployments tests.core.test_frontend_integration
```

11 new tests passed on Linux, including real report projections, malformed/oversized/symlink report handling, missing candidates, paired cohorts, private data exclusion, and all supported reports rendered through a Streamlit call recorder. The optional live inspection test mocks the existing API client and confirms it only polls on explicit action. The 103 selected pre-existing regression tests passed. No actual paid API call was made. Streamlit itself is unavailable in the implementation environment; graphical rendering (including heatmap styling), Windows tests, and actual authenticated live job inspection remain for local verification. Full historical suite not rerun.

Local checks: select Evaluation and models and confirm 94/102 and the matrix; inspect Claude Haiku 5.5 support; toggle row normalization; inspect greedy round 1 and later rounds; verify five-probe selection in the panel budget report; switch full vs shared comparison; view dataset overlap; inspect mock diagnostics; review experiment inventory; optionally read an existing owned job; switch back to chatbot without submitting a request. F6.1 local verification is not independently confirmed by this milestone.

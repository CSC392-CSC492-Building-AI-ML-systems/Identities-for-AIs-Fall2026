# F7 — Application polish and prototype demonstration

**Baseline:** F8 + F6.3 settings/registry release. F7 changes only the frontend, adds a credential-free demonstration command, tests and documentation. All classifier artifacts, profiles, data, cards, backend API/schema, thresholds and probe collection behavior remain unchanged. No automatic activation, retraining or paid requests were introduced.

## Everyday chat

- Empty chat provides direct buttons to Settings and the offline demo. The main chat shows its saved profile, target and request budget; edit Settings separately. The local development bearer token remains in the sidebar because it is shared by authenticated pages.
- Prior messages are displayed in chronological session order, with a compact status and expected identity. Earlier snapshots can be opened by selecting their stable job ID. Existing saved cards remain authoritative; no inference or charge for looking at them.
- Model information uses native Streamlit status components, neutral wording for an unconfirmed match, card availability and field coverage summaries. Expected and candidate cards are expandable; the expected card is initially expanded during progressive delivery. Differences are grouped by domain with stacked Expected/Candidate fields so long values do not require narrow side-by-side columns. Output and fields remain plain text, not executable HTML or remote Markdown content.
- Technical job details and classifier diagnostics remain secondary. Allowlisted error messages explain next actions without displaying raw provider error bodies or automatically retrying. Paused or failed polling does not cancel a job.
- Changing provider, route, credential, expected identity or reviewed baseline clears the displayed conversation and provider context. Changing fingerprinting profile alone preserves context. An explicitly retrieved historical job can be inspected but is not added to the local conversation or provider history. A completed initial reply is retained as context even if later fingerprinting fails. Failed jobs with no reply do not add a provider context pair. Limits remain four pairs / 24,000 characters, 8,000-character prompt, and 20 displayed local submitted-turn snapshots.
- Settings clearly distinguish saved configuration from edits. Changing target/profile/credential fields resets the unsaved authorization checkboxes. Provider-specific key fields do not prefill a different provider's key. Clearing settings clears the local displayed conversation but does not delete encrypted job history. The operator must explicitly save settings to apply edits; the existing API still enforces authorization.

## Launch on Windows

Stop the previous Streamlit process; extract the incremental ZIP at repository root (merge overlapping edits). Backend and worker code is unchanged; if they are already running from F6.3 they do not need to be restarted for the frontend-only changes. Launch from the root using the existing environment:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -B -m unittest tests.core.test_f7_polish -v
python -B system/tools/demo_f7.py
```

The second command runs actual RF V2 inference on a recorded trace twice with two different expected identities. It exits nonzero if any check fails. It makes zero external target or judge calls; the mock Harness abstains. It is a deterministic feature demo, not new accuracy evidence, and the mismatch is intentionally constructed by changing the expectation.

```powershell
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

For live chat, start the existing API and worker as in [F6.3](SETTINGS_REGISTRY_F63.md). The default profile remains combined V2. V3 is experimental; only an actual judge configured with `--allow-live-judge` and explicit consent provides real Harness evidence. For reviewed model registration, set `SYSTEM_ENABLE_LOCAL_MODEL_ONBOARDING=1` in the frontend terminal before launch, as in F6.3. Do not expose this local research prototype publicly.

## Demonstration script (credential-free first)

1. Open Chat and use the shortcut to Offline demonstration. Select recorded Claude Haiku 4.5 / BK4 / sample 0. Choose Claude Haiku 4.5 as expectation and run. Show the synthetic reply, unconfirmed matching candidate, reference card, and collapsed evidence. Six additional recorded probes, zero external requests.
2. With the same trace, choose Llama 3.1 8B as expectation and run again. Show potential model change, both available cards and documented field differences. This is a simulated expectation mismatch, not a verified underlying model swap.
3. Open Research dashboard. Show stored RF V2 query-budget curve and V3 open-set results; explain sample counts, unseen false matches and limitations. No API key is needed. Avoid comparing metrics from incompatible cohorts as a leaderboard.
4. Open Registry. Show selectable profile versions, supported identities and checksums; preview custom registration without committing it if demonstrating on a shared repository. Registration does not teach classifiers a new identity.
5. Optional authorized live demo: save Settings with a known supported model and RF-only profile; send two short context-linked messages (up to 12 target requests). Show reply before analysis completes, profile/artifact evidence, visible transcript and prior card review. Then switch profile and verify context persists; switch target and verify local conversation resets. Do not make actual extra calls solely to demonstrate failures. Real Harness replay remains a separate paid research experiment.

## Local acceptance checklist

- [ ] Both scripted demo scenarios pass.
- [ ] Chat shortcuts, sidebar navigation, and save/clear Settings work; pending jobs cannot be accidentally resubmitted.
- [ ] Light and dark Streamlit themes: readable status labels, card values, long lines, grouped differences and research matrices; inspect both full and narrow windows.
- [ ] Prior messages visible, earlier card snapshots inspectable, and explicit historical retrieval does not seed context.
- [ ] Profile-only changes preserve context; changed provider/route/key/expected baseline clears previous display/context; changing provider does not prefill another provider's key.
- [ ] If running live: verify progressive answer, final model-card result, preserved original answer and independently queried probes. Use only approved API access.
- [ ] Research and Registry still open; custom model preview and registration restrictions preserved.

## Verification and remaining work

In the implementation environment: 10 F7 unit/presentation tests and 115 existing focused regression tests passed; both offline demo scenarios passed with actual RF V2 and mock Harness. No external requests. Streamlit is unavailable in this environment; browser rendering, theme switching, Windows-specific behavior and actual provider behavior were not independently tested. Full historical suite not rerun. Frontend test calls use a recorder, not actual Streamlit widget lifecycle. Local acceptance remains necessary.

Current backlog summary: see the top of `system/TBD.md` for active work. Older entries are retained as historical evidence, not current status. F7 does not resolve incomplete model cards, real Harness quality, LoRA, open-set rejection, expanded prompt search, production authentication or retention. Review existing data and classifier publication policies before activation. The six V3 designated unseen identities have already been inspected in evaluation; use fresh model-disjoint data for final claims.

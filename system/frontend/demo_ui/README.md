# Final live UI — sequential identification

Use the [root quick start](../../../README.md) for installation, credentials and all four live profiles. The only combined option is RF V3 → Harness V3 → LoRA V3.11, with thresholds 0.45 / 0.85 / 0.65. The following earlier milestone notes are historical and do not describe the current live profile allowlist.

The conversation keeps each reply uncluttered with a compact identification status and a **Model cards** popover. Open it to inspect expected, candidate and family/developer cards, potential differences and (for the current or retrieved job) diagnostic evidence. Earlier turns keep their own snapshots. The final polish also publishes real worker stage/phase telemetry and sanitized provider error details through the existing owner-scoped job status endpoint. Only a small progress fragment polls every two seconds; the transcript, copy controls and model-card popovers remain outside it. Clear conversation resets only local displayed context and is disabled during active work. Restart the API, worker and frontend together for the additive SQLite migration; no new dependencies. Browser/clipboard validation remains required.

# Model Change Monitor — integrated frontend (F2–F4)

Start from repository root in a compatible Python environment:

```powershell
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Offline demonstration uses the real RF v2 and mock judge without keys, GPU, or a separate backend. Live analysis uses the existing localhost FastAPI Stage 2 worker and requires authorized target access. See [full launch guide](../../docs/FRONTEND_INTEGRATION.md). Candidate-only results; no confirmed drift or automatic baseline changes. The Monitored deployments page now supports reviewed history and snapshot comparisons. Offline card browsing is read-only. See [F4 guide](../../docs/FRONTEND_F4.md). `upstream/` contains the original app/bridge/requirements/launcher as inert `.source` references; `UPSTREAM_README.md` and `SOURCE_MANIFEST.json` preserve source provenance. The previous archived tests remain in root `tests/frontend/reference/`.

The HTTP client and replay service have been tested with real RF inference; interactive Streamlit rendering/polling is not yet verified. Do not expose this prototype publicly.

F5 adds provider-aware live jobs and deployment forms (OpenAI, Anthropic, Google, local Ollama). See `../../docs/FRONTEND_F5.md` for the current commands, separate judge authorization and remaining live/browser validation.

Current UI: [chat-first F6](../../docs/CHAT_FIRST_F6.md) and [conversational/progressive-reply follow-up](../../docs/CHAT_CONVERSATION_F6.md). The latter supersedes the old independent-message and wait-for-analysis limitations. Restart API and worker for the additive DB migration. Browser verification remains pending.

F6.2 adds the separate **Research dashboard**. Local historical reports need no backend or credentials. Optional existing-job diagnostics use an authenticated localhost read only. See [F6.2 research dashboard guide](../../docs/RESEARCH_DASHBOARD_F62.md).

F6.3: use [Settings and Registry guide](../../docs/SETTINGS_REGISTRY_F63.md) for selectable per-job RF/Harness V2/V3 profiles, native theme styling and reviewed custom target onboarding. Restart all services; no manual worker profile switch is required for new chatbot jobs.

F7: see [prototype polish and demonstration](../../docs/PROTOTYPE_F7.md) for visible conversation history, connection isolation, compact cards, guided errors and the credential-free `system/tools/demo_f7.py` acceptance command.

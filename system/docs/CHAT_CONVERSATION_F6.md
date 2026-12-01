# F6 follow-up — conversational context and progressive replies

This follows the chat-first product workflow, not a classifier dashboard. The original target answer and expected model card are shown before the identification work finishes. Final candidate cards and potential differences replace the pending status; raw scores remain in the evidence expander. Review-only semantics remain unchanged.

## Local installation and verification (Windows PowerShell)

Overlay the incremental root ZIP on the chat-first F6 checkout. Preserve `.git`, the virtual environment, existing `.local` files, credentials and database. Stop the server/worker before overlaying; restart both to load the additive database migration. Use the same Fernet key. Do not regenerate local credentials.

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
python -B -m unittest tests.core.test_chat_conversation -v
```

Terminal 1 (API):
```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Terminal 2 (worker):
```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```

Use the mock judge first. For real judge use the previously validated separate `GEMINI_API_KEY` and `--allow-live-judge`, with per-job consent. Terminal 3 (UI):
```powershell
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open http://127.0.0.1:8501. Activate the environment in each terminal from the repository root. Select Chat / live analysis, local bearer token, Google, routing `gemini-3.1-pro-preview`, expected `gemini-3.1-pro`, and target API key. Authorize target calls and keep **Send recent chat context to this target** checked. Submit:

1. `My favorite number is 37. Acknowledge it in one sentence.` Wait for the card analysis to finish. The answer and expected card should appear as soon as the complete initial reply is available; pending status remains until identification finishes.
2. `What is my favorite number?` The UI should report one earlier turn sent. Verify that the reply correctly recalls 37. This is an actual provider test, not guaranteed by mock tests. Both messages authorize up to seven target requests each (14 total), and optionally one judge request each. Longer context can raise input-token costs.
3. Inspect expected model card, candidate comparison and fingerprinting evidence. Review the first turn's card snapshot using the earlier-message selector. Start a new conversation (does not delete saved jobs). For a separate mismatch demonstration, deliberately set a different expected identity; this is a synthetic expectation mismatch, not an observed model swap. Offline demonstration still needs no API or server and uses synthetic initial answer with real RF replay.

## Semantics and API

- Optional `conversation_history` on `CreateLiveJobRequest`: ordered pairs `{prompt, reply}` (strings). Maximum four pairs, 24,000 total characters; prompt per pair <= 8,000 characters, reply <= 24,000; no additional fields. Only chat mode permits nonempty history. This is **client-provided conversation text**, not independently verified history. The frontend assembles it from locally completed chat jobs that it submitted, scoped to provider, route/deployment, expected identity, baseline revision and key fingerprint. Changing settings resets context; imported/resumed jobs do not enter it automatically. Older displayed turns stay in the session until reset. Entire oldest pairs are dropped for size; if the newest pair itself exceeds the bound, it is not partially transmitted. Unchecking context makes the next request independent. No provider conversation IDs or persistent server-side conversation registry.
- Native user/assistant message structures for OpenAI, Anthropic, Google (user/model), Ollama. The initial user-message request alone receives history. Fingerprinting probes use the identical stateless payload and same provider route as before. No expected card/model metadata or context is directly sent to the judge. A target answer may naturally contain information from prior messages; only use authorized nonconfidential content. The RF v2 features still use only their five unchanged probes. No retraining or threshold changes.
- The worker publishes an encrypted `partial_chat_turn` through the existing owner-scoped GET job API after the initial reply, before fingerprinting. It uses the pinned expected snapshot, empty candidates and insufficient-evidence relation; running status means evidence is pending. The UI polls every two seconds by default. On success the final result replaces the partial copy; if an unexpected analysis failure occurs after the reply, the partial is retained and remains retrievable. A failed initial target call cannot produce a partial. No token-level streaming, no extra calls, no cancellation, no automatic retries. While pending, the UI disables additional submissions. Pausing polling is not cancellation. Non-chat jobs do not persist partial replies.
- The SQLite migration adds a nullable `partial_ciphertext` column; old jobs still read, but earlier jobs without retained answers cannot recover them. The encrypted request holds recent context until completion/failure; retained results contain the current turn's prompt/reply and card snapshots. Failed/interrupted partial replies also persist. No automated retention/deletion policy or production auth. `Start new conversation` clears the browser/server session view/context only, not the database. Use only nonconfidential prompts. Review local data retention with the team.
- The same chat-first rules apply: expected card when evidence matches, both cards for potential mismatch, insufficient evidence on abstention/error, no automatic identity acceptance or baseline changes. Do not present model attribution as verified.

## Validation

112 focused test executions passed (includes inherited fixture tests); six new distinct tests cover native payloads, context bounds, owner/worker isolation, early reply before all six probes with real RF, rejected invalid history before credential storage, and preservation after an unexpected pipeline failure. No external calls. Existing SQLite resource warnings remain. No full historical suite, live multi-turn provider call or browser rendering test: Streamlit installation was attempted but unavailable in this execution environment. Local UI acceptance above remains necessary. Actual target/real judge performance and costs may differ. Source-pinned release evaluation evidence should be regenerated if publishing changes to the runtime.

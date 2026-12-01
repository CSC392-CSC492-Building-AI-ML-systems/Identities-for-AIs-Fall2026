# Chat-first F6 + Harness diagnostics (F5 follow-up)

The primary product is a chatbot with model documentation, not a classifier dashboard. The user sets a provider route and expected canonical identity (or selects an owned deployment with a reviewed baseline), then submits an ordinary message. The backend gets the original reply, collects its existing six additional probes, and returns the reply alongside expected/candidate cards. The expected identity is not supplied as classifier evidence. Stage 1 is off; LoRA is not selected. RF and Harness use the existing versioned artifacts.

## Install / run (PowerShell from repository root)

Overlay the root-level update on F5, including both prior provider hotfixes. Keep `.git`, `.venv-lora`, `system/.local` and keys. Restart both API and worker; old jobs cannot retrospectively recover replies. In every terminal activate the existing environment with `.\.venv-lora\Scripts\Activate.ps1`.

```powershell
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
python -B -m unittest tests.core.test_chat_first -v
```

Terminal 1:
```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```
Terminal 2:
```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m system.backend.worker --kind stage2 --loop --poll-seconds 1
```
For real judge only, set `GEMINI_API_KEY` in Terminal 2 and add `--allow-live-judge` as in F5. Separately authorize each cloud job in the UI. Terminal 3:
```powershell
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```
Open http://127.0.0.1:8501. Offline demonstration does not require server/worker/credentials. Select recorded Claude Haiku 4.5 / BK4 / sample 0, then choose expected Claude Haiku 4.5 (match) or Llama 3.1 8B (mismatch). The initial reply in offline mode is explicitly synthetic. For actual chat, enter local bearer token, select Google, routing `gemini-3.1-pro-preview`, expected canonical `gemini-3.1-pro`, target key and consent; use chat input. Up to 7 target queries and optionally one external judge call; not automatic retries. Use nonconfidential data only. For mismatch demo, deliberately choose a different expected identity; this simulates a mismatch, not an actual model swap.

## Semantics and data

New optional request fields `include_chat_turn` and `expected_model_id` on existing live-job API. Linked jobs derive their expectation from the pinned reviewed baseline, and reject a second expectation. Unlinked chat requires a valid catalog ID. Expected card snapshot is captured at submission. Owner-scoped encrypted queued request and result now include original prompt/reply and card documentation ONLY if chat was requested. This changes retention: don't send confidential data; no automated deletion policy added. Provider API key stays in existing temporary vault; no keys/exception bodies/raw probes/judge free-text in diagnostics. Chat history is a local display of independent stateless messages (up to 20 earlier results), not provider conversation memory. The UI waits for the job; not streaming the initial answer. Earlier legacy job results lack the original answer and cannot recover it.

`ui_result.chat_turn` is additive: prompt, reply, expected card (or unavailable), expected source, candidate cards with comparisons, relation, identity_confirmed=false. Match = no mismatch detected, not proof of continuity. Mismatch = possible change, not confirmed. Disagreement = multiple distinct candidates; no usable candidate = insufficient evidence. Expected model/card remains available even if the fingerprint methods fail after initial response. Initial provider failure cannot yield an answer. Existing reviewed history never auto-updates. No missing card content is invented. Candidate card snapshots at completion are from authoritative sibling `cards/`; diffs use the existing field comparison code, not legal conclusions.

Harness diagnostics expose canonical initial judge prediction when mappable, fit score, probe/check categories, rule category, sibling adjustment, legacy handoff, or sanitized error category. No pinned rules or reference content changed. Prior job abstentions cannot be reconstructed; reproduce on recorded validation data with a **new** output file and explicit live-judge authorization. The standalone evaluator now includes structured diagnostics per row. Mock results are not accuracy evidence. No classifier threshold/calibration changes.

## Evidence and boundaries

User's live RF tests on Gemini 3.1 Pro returned correct top-1 candidates with scores 0.29 and 0.36 (two runs, not an accuracy estimate). Real Harness enabled returned abstention on second live run. User's three-case recorded Harness validation returned two correct candidates and one error (2/3 all-case candidate accuracy, 2/2 conditional accuracy; no accepted identity). This patch uses simulated transports and real RF weights, not additional paid requests. Browser rendering and actual live chat must be validated locally: Streamlit is not installed in the development execution environment. The research visualization/registry dashboards remain future work; no production auth, calibration, unknown-family recognition, or LoRA training performed. No cards, data, manifests or weights changed. Prior source-pinned release evidence may require regeneration. See TBD for current status.

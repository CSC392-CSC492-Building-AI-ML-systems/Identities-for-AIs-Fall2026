# F4 — deployment monitoring and model cards

The Streamlit demo now exposes the existing authenticated M5/M6 history/card API. No new backend, database, identity acceptance policy, or provider transport was added. Stage 1 and actual LoRA training remain deferred. This is a localhost research prototype.

## Launch (PowerShell from repository root)

Use the F2/F3 environment and the existing installation commands:

```powershell
.\.venv-lora\Scripts\Activate.ps1
python -m pip install -r system/requirements-integrated.txt
python -m pip install -r system/requirements-backend.txt
python -m pip install -r system/frontend/demo_ui/requirements.txt
```

Provision local development authentication once if not already configured (`python -m system.backend.security.setup_dev_auth --user developer`; retain the emitted token privately). Do not rotate an existing token unnecessarily. If not previously configured, create the local crypto key with `python -m system.backend.security.setup_dev_crypto`. See `BACKEND_STAGE2_REVIEW.md` for the existing local setup.

Terminal A (API; same environment):

```powershell
$env:SYSTEM_JOB_FERNET_KEY = (Get-Content system/.local/dev_job.key -Raw).Trim()
python -m uvicorn system.backend.app:app --host 127.0.0.1 --port 8000
```

Terminal B (UI; same environment):

```powershell
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

Open http://127.0.0.1:8501. A worker and a target API key are **not needed** to register a deployment, record reviewed baselines, read cards, or browse history. If you also want to perform an authorized live Stage 2 analysis, start a third terminal with the same crypto environment variable and run `python -m system.backend.worker --kind stage2 --loop --poll-seconds 1`. Live analysis may incur costs; real judge requires separate configuration and consent. No external API calls were made for F4.

## F4 walkthrough

1. Select **Monitored deployments** and enter the existing local development bearer token. Register a descriptive label and actual OpenAI routing ID (or a fictitious routing ID for a history-only test). No target API key is required or saved in the history tables.
2. Choose the owned deployment. It begins with no reviewed baseline. In **Record a new manually reviewed baseline**, independently select the catalog identity, enter a meaningful 10–500 character review note, and check the explicit acknowledgement. Appending creates revision 1 and a snapshot of the available authoritative card. Never put secrets in notes or labels. The checkbox records human assertion, not scientific verification.
3. Select **Live analysis**, choose **Owned deployment ID** and select the saved deployment. The API pins the then-current baseline revision when a job is submitted. Only do this with an authorized target and real routing ID/key. A candidate may match or differ from the pinned baseline, or methods may disagree. None of these statuses confirms a new identity. Inspect candidate reference cards without promoting a candidate.
4. If independent evidence later establishes a different model, return to **Monitored deployments** and append another manually reviewed revision. The latest comparison shows before/after identities, family changes, and differences between the two saved card snapshots. Value/availability and citation/source changes are distinguished. Missing snapshots or fields are displayed as unavailable, not zero changes. Existing historical cards may be incomplete/outdated; card data is not legal advice or proof of compliance.
5. Review earlier revisions, snapshots/digests and linked job metadata. Copy a Stage 2 job ID into the existing Live analysis resume field to retrieve the actual result. Job listing includes legacy jobs; only Stage 2 review jobs are supported by that resume view. No automatic history updates.

For a **local history-only demonstration** use a clearly labelled disposable test deployment and explicitly note that the two manual entries are synthetic demonstration assertions. Llama 3.1 8B and Qwen3 8B have cards in the shipped repository and demonstrate cross-family card differences. Do not present a simulated pair as an observed swap. A real monitoring history should only contain independently reviewed identities.

## Offline cards

Select **Offline demonstration**, run a recorded trace, and expand **Candidate reference cards**. You can also browse any registered identity using **Browse repository model cards (offline, read-only)**. This calls the exact same `RepositoryCards` service as the API, without a token, server, worker, GPU or external calls. It does not write history or fabricate a deployment/baseline. Candidate cards are reference material, not evidence of identity. Missing cards are explicitly shown as unavailable. The UI renders values and sources as plain text/JSON, not unsafe HTML.

## API integration

The existing endpoints are unchanged:

- `POST /api/v1/deployments` (201), `GET /api/v1/deployments`, `GET /api/v1/deployments/{id}`
- `POST /api/v1/deployments/{id}/baselines` (201), explicit `acknowledge_manual_review: true` and `review_note`
- `GET /api/v1/deployments/{id}/history`, `/changes`, `/jobs`
- `GET /api/v1/models/{model_id}/card`

`frontend/demo_ui/backend.py` validates response shapes and path segments, uses existing request schemas, accepts the correct 201 response for history writes, never follows redirects or retries writes, and omits raw HTTP error bodies. `history.py` provides frontend contracts and descriptive candidate/baseline relations. `deployments.py` provides Streamlit views. The existing OpenAPI contract is unchanged. Owner-scoped access is enforced server-side. Token changes clear scoped UI state. The UI refreshes before a manual append and detects an observed stale revision; the existing backend does not provide an atomic compare-and-swap revision precondition, so this is not protection against concurrent reviewers racing. Use one local reviewer at a time. A failed write may have succeeded; refresh history before manually retrying.

## Verification

From root:

```powershell
python -B -m unittest tests.core.test_frontend_deployments tests.core.test_frontend_integration -v
python -B -m unittest discover -s tests/core -p 'test_backend*.py'
```

8 new F4 tests and 8 existing frontend tests passed (16 total), plus all 89 backend regression tests. The real RF worker test submitted a deployment-linked job using stored responses, appended a second manual baseline before execution, and verified that the result retained revision 1, returned the unconfirmed Claude candidate, and did not change either history entry. Seven replayed queries, zero paid calls. Real repository cards were retrieved and diffed through the actual API in isolated SQLite databases. Missing cards, manual approval, invalid paths, response mismatch and owner isolation were checked. No fixture history shipped. Streamlit is unavailable in the execution environment, so browser rendering, form state, polling and actual PowerShell execution are not verified. Python syntax checked; full historical suite not rerun. Existing backend SQLite resource warnings remain. Next: F5 authorized provider/judge requests, including live successful blank semantics; F6 browser verification and refinement; F7 demonstration.

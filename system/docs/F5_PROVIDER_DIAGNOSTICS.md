# F5 provider diagnostics hotfix

Run from the repository root, with the F5 virtual environment active. The tool sends exactly one short target request using the same 512-token cap, 25-second timeout and strict completed-text parser as F5. It does not contact FastAPI, SQLite, the worker, Harness or RF. Use `--allow-request` only if authorized to make a potentially billable request. Enter only the API key at the hidden prompt. No credentials, raw provider bodies or response text are printed.

```powershell
python -m system.backend.diagnose_target --provider google --model gemini-3.1-pro-preview --allow-request
```

Output includes status, HTTP status (null if no response), category on failure, and allowlisted finish metadata. 400/404 can indicate model, request or access issues; 429 can indicate quota or throttling; HTTP 200 with MAX_TOKENS indicates truncation. A success only verifies this short request, not a full panel.

The worker also logs sanitized error categories for the initial or additional probe and preserves the original public PROVIDER_ERROR job contract. Restart the worker after applying this update. Old job failures cannot be diagnosed retroactively. No inference limits, credentials, registered artifacts, dataset manifests or acceptance rules are changed. Four diagnostic tests and eight existing F5 provider tests passed using simulated transports; actual provider calls have not been made. The full suite has not been rerun.

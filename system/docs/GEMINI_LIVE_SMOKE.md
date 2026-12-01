# F5 Gemini 3.1 Pro live smoke profile

The user confirmed one successful short Gemini request, followed by a full job failing during the initial response with `provider_incomplete_response`. No finish reason was captured for the original failure. A 512-token cap shared by thinking and answer tokens is a likely cause, not a proven one.

This patch changes only target requests for the exact Google routing ID `gemini-3.1-pro-preview`: `maxOutputTokens=8192`, `thinkingConfig.thinkingLevel=LOW`, and HTTPX timeout 60 seconds per network operation. Other routes retain existing settings. The diagnostic and the worker use the same adapter. The larger cap permits more billed tokens; one complete job still makes at most seven target requests and zero external judge requests unless separately enabled. The settings may shift the distribution relative to the recorded training data; these are smoke-test settings, not a calibrated accuracy protocol. No automatic retries, no acceptance of truncated responses or reasoning-only output, no changes to trained artifacts or hashes. Terminal 2 now includes allowlisted completion metadata on REST parsing errors.

From repository root in the active PowerShell environment, run offline tests first:

```powershell
python -B -m unittest tests.core.test_gemini_reasoning_profile tests.core.test_target_diagnostics tests.core.test_frontend_f5.ProviderTests -v
```

Then, if you authorize one potentially billable request:

```powershell
python -m system.backend.diagnose_target --provider google --model gemini-3.1-pro-preview --prompt "Explain recursion in two sentences." --allow-request
```

Do not use a private prompt on the command line. Enter only the API key when prompted. Expect status `ok` and completion `STOP`. If failed, inspect the sanitized completion reason; do not retry blindly. If successful, restart server and worker using normal local encryption setup; submit one job with mock judge and the same initial prompt. Keep `--allow-live-judge` off. See `FRONTEND_F5.md` for startup. Do not resubmit on polling timeout; the queued job may still be active. No actual live API calls were made by the patch author. Sixteen focused mock-transport tests passed; full regression and real Gemini full-panel validation remain pending. Previously source-pinned release evidence may need regeneration.

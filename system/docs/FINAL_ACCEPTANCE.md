# Final acceptance and reviewer access

Feature freeze: the four live API profiles are RF V3, Harness V3, LoRA V3.11 and the sequential RF V3 (0.45) → Harness V3 (0.85) → LoRA V3.11 (0.65) policy. New live chat jobs use Sequential only; standalone testing uses authenticated API clients. Do not add features unless a release-blocking issue is found. The final sequence's 75% reported result is developmental, not an independent accuracy claim.

## A. Clean installation (no external requests)

Use a fresh checkout on another team member's computer, with Python 3.11/3.12 and the root README. Obtain actual model artifacts, not Git LFS pointer files. Do not copy another developer's `.local` directory or virtual environment. Do not run paid jobs until the owner authorizes the target and judge charges.

Run from the repository root in the active environment:

```text
python -m pip check
python -B system/tools/check_live_profiles.py --profile rf_v3
python -B system/tools/check_lora_v311.py
python -B system/tools/demo_f7.py
python system/run.py test
```

The RF preflight should report READY, the LoRA bundle check should report integrity true (unbound is expected on a fresh checkout), and the demo should end with `"passed": true`. The test launcher uses isolated temporary auth, database and vault paths and removes inherited provider keys and operator flags from the test subprocess. Full core tests may take time; historical Stage 1 tests are optional (`python system/run.py test --research`). Do not interpret a successful mock test as a real model identification result.

| Check | Pass condition |
|---|---|
| Environment | Dependencies install and `pip check` succeeds |
| Developer credentials | Unique local token, key generated; a second crypto setup preserves the key |
| API | `/health` reports `ok`; `/api/v1/capabilities` reports live jobs available |
| Worker | Starts without errors with the same DB and encryption key |
| UI | Loads from localhost; no browser traceback; each reply has its own Model cards popover |
| Offline replay | Recorded match and potential mismatch; candidate not confirmed, cards available |
| Settings | Saved values persist after in-app navigation; browser refresh may reset the session; target changes require renewed consent |
| Auth isolation | Wrong token rejected; separate users cannot access each other's jobs/deployments |

## B. Live acceptance (requires explicit authorization)

Configure a non-confidential test target, with an exact route and expected model. A target route is not proof of identity. Use the same target and short prompt for these smoke tests, e.g. `Explain recursion in two sentences.` A wrong candidate is a research error to record, not automatically an infrastructure failure.

| Profile | Required preflight | Expected operational behavior |
|---|---|---|
| RF V3 | `--profile rf_v3` | Five independent probes; no judge; no neural model |
| Harness V3 | `--profile harness_v3 --allow-live-judge` | Six probes; actual judge response, or explicit error/abstention |
| LoRA V3.11 | `--profile lora_v311` | Six probes; actual local inference; no judge |
| Sequential | `--profile sequential_v311 --allow-live-judge` | Five or six probes; RF first; only call later methods on handoff |

Test RF/Harness/LoRA through the live-job API, not the UI; test Sequential in the chat. Each preflight above uses `python -B system/tools/check_live_profiles.py` with the specified flags. Complete the LoRA base-revision binding and smoke inference first. Set `SYSTEM_ENABLE_EXPERIMENTAL_LORA=1` in each service terminal (including the API) and in the terminal running the LoRA and sequential preflight commands; in PowerShell use `$env:SYSTEM_ENABLE_EXPERIMENTAL_LORA = '1'`. A result of `LORA_OPERATOR_DISABLED` indicates the missing flag, not a weight failure. Restart the API and worker if originally launched without it. The initial missing base score head warning is expected; trained adapter tensor verification and smoke inference must pass. Complete judge configuration in the worker terminal before judge-enabled preflights. Verify the original answer appears independently, no original chat content enters fingerprinting, results remain review-only, and model cards match supported evidence. Check the handoff trace, including skipped stages. Don't force low-confidence behavior by choosing a wrong expected model: the expected model is a comparison baseline, not a classifier input. Automated sequential tests cover deterministic boundary and failure cases; live runs may not exercise every branch.

For the per-response card UI, submit two authorized turns and open/close each **Model cards** popover independently. Verify the earlier turn still displays its own snapshot, that expected/candidate/fallback cards and available differences are readable, and that opening/closing the popover does not submit another job. Verify pending and failed analysis retain the original reply. Use the recorded demo first to check the popup without paid calls.

**Final chat quality-of-life acceptance:**

| Check | Expected behavior |
|---|---|
| Worker progress | Queued/waiting or the actual executing classifier; probe collection and inference distinguished. Fast methods may finish between polls. No skipped method is reported as running. |
| Stable chat during polling | Existing replies, copy controls and card popovers do not get rebuilt every two seconds. One transcript refresh when the first answer arrives and one at terminal status are expected. Pause/resume refresh must not cancel or resubmit a job. |
| Clear conversation | Disabled during an active job; once idle clears displayed turns/context without changing credentials, settings or stored jobs. |
| Markdown replies | Headings, emphasis, lists, fenced code, tables and dollar-delimited math render in the assistant reply; raw HTML is disabled, and replies containing image openers fall back to literal text. User prompts and card/evidence fields remain unchanged. |
| Copy response | Copies exactly the selected reply, including line breaks and Unicode. No external network or new fingerprinting request. If clipboard access is blocked, use manual selection. |
| Compact identification status | Pending, no mismatch, potential mismatch, unseen and incomplete analysis remain visually distinct; no confirmed identity claim. |
| Provider and judge errors | Token limit, rate limit, credentials, timeout and other supported categories display actionable guidance; raw provider output/credentials are never displayed; no retries. A probe failure does not erase the original answer. |

Restart all three services after this update. The existing SQLite database is migrated additively on startup; retain your database and key files. Automated tests cannot certify the visual flashing or clipboard behavior in a real browser.

One smoke per profile requires up to 27 target calls total (including four ordinary answers; RF 6, Harness 7, LoRA 7, sequential at most 7), and up to two judge case invocations. These are logical request ceilings, not dollar estimates. Actual costs and latency vary by provider. Do not automatically resubmit failed jobs. For an optional second target or repeat, obtain separate authorization. Record date, profile, routing ID, observed candidate or unseen/needs review, probe count, judge invocation, latency, expected comparison and pass/fail. Do not store credentials or confidential responses in the report.

## C. Reviewer handoff

Recommended: share the repository/archive, root README and the reported experimental results, and demonstrate the full sequential profile on a configured team machine. Reviewers can run the credential-free recorded demonstration without keys; for live testing they generate their own local developer token and supply an authorized target key (or use local Ollama). A local token is not a provider key and will not work on another independently provisioned checkout. For the full sequence, the host needs a separately configured judge key and cached Qwen base weights. Use Git LFS or an approved artifact distribution channel for the 141 MiB LoRA file; verify checksums after checkout.

If remote live access is necessary, prefer a **private** team-controlled machine accessed through an authenticated SSH tunnel or institution-approved private network. Keep all three services bound to localhost, and give each authorized reviewer a separate backend token. For example, on a reviewer machine with authorized SSH access to a configured host:

```text
ssh -N -L 8501:127.0.0.1:8501 reviewer@your-host
```

Replace the example SSH account/host; the reviewer opens `http://127.0.0.1:8501` locally. Only the Streamlit port needs forwarding, because Streamlit talks to the API on the host loopback. This is a topology suggestion, not a deployed or tested remote service. Provision each reviewer token on the host, not the reviewer laptop, and restart the API after provisioning. Keep provider keys and the Fernet key on the host or in the reviewer's authorized session; never share your own keys or publicly expose the ports. Limit review access and run duration, set provider budget/quota limits, and shut down access when review ends. Avoid confidential content.

Do not deploy the current live UI on an unrestricted public URL. The backend explicitly lacks production login, managed secrets, HTTPS and rate limiting. Public hosting would require access control, TLS, per-user quotas/rate limits, secret handling and abuse/cost controls; it also needs persistent coordinated API/worker storage and adequate RAM for LoRA. If a public link is mandatory, consider a separately isolated offline-only demo that cannot make live calls, after verifying data redistribution permissions. That is not included or deployed by this change.

## D. Acceptance outcome

Mark each check as pass/fail/not run, and attach sanitized error details. Release blockers: failed fresh setup, unusable UI, unauthorized access, duplicate or unintended billable requests, missing model artifacts, broken stage handoff, or a failed inference reported as a valid unseen prediction. Known accuracy limitations, including unseen false acceptance and developmental LoRA training overlap, must be clearly reported, not disguised as successful identification. No additional infrastructure is required for the local prototype.

### Baseline verification — December 2, 2026

The final sequential ZIP was extracted to an isolated Linux checkout. The stale historical Gemini mock-transport assertion was updated from 2,048 to 4,096 tokens, matching the already-implemented transport. No runtime or classifier logic was changed. With Python 3.13.5 and scikit-learn 1.8.0, `PYTHONPATH=system:. python -B system/run.py test` completed **545/545** core tests in 67.283 seconds. RF V3 preflight reported READY; the recorded RF V2 demonstration passed both scenarios (15 checks); LoRA bundle integrity passed but base revision was unbound. The actual credential setup commands, Uvicorn loopback health/capabilities, unauthorized/authorized deployment list responses (401/200) and an empty-queue Stage 2 worker `--once` succeeded with a temporary isolated key, token file, database and vault. No external provider calls were made.

Limitations: this used existing installed dependencies, not a fresh pip installation; Streamlit, Transformers and PEFT were not installed in the verification environment. No Windows/macOS GUI session, actual target calls, real judge calls or neural inference were verified. Historical research tests were not rerun. No online service has been deployed.

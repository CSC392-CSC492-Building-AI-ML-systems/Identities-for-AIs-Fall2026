# F7 live profile troubleshooting

A `PROFILE_UNAVAILABLE` failure is produced before any target or judge request. The old worker grouped several unrelated errors under that code; the operator's actual cause has not yet been established. This update improves failure categories and supplies an offline preflight using the same profile builder as the worker. It does not bypass checks or retry jobs.

1. Stop all old API, worker and frontend processes. Extract the incremental archive into the F7 repository root. Preserve `system/.local`, credentials, databases and the virtual environment.
2. Activate `.venv-lora`. Run `python -B -m unittest tests.core.test_profiles_registry tests.core.test_f7_polish tests.core.test_chat_conversation tests.core.test_backend_stage2 -v` (49 tests in the supplied release).
3. Run `python -B system/tools/check_live_profiles.py --profile rf_v3`. Other IDs: `rf_v2`, `combined_v2`, `combined_v3`, `harness_v2`, `harness_v3`. RF and combined profiles can be checked without the external judge. For a real judge, use a Harness or combined profile with `--allow-live-judge` in the worker's environment. Both current Harness manifests specify Google; the `GEMINI_API_KEY` must be available in that terminal. This is only a presence check, not proof of key validity. Never share its value.
4. `READY` means local artifacts and gateway construction passed, including RF lazy weight-loading checks. `ARTIFACT_NOT_READY` lists missing or mismatched required files; recover matching trusted artifacts rather than regenerating hashes. `CHECK_FAILED` reports a local phase and exception type; for RF also inspect scikit-learn version and exact feature-source match. The diagnostic never calls target providers or judges or writes jobs.
5. Launch the API and Stage 2 worker with the same existing key as before. Standard worker: `python -B -m system.backend.worker --kind stage2 --loop --poll-seconds 1`. Real judge worker: same command with `--allow-live-judge` (configured judge credential required). Restart Streamlit. For the first live test, select RF-only with external judge consent off. Save settings and explicitly submit a new message; no old job is automatically retried.

| Job code | Action |
|---|---|
| JUDGE_OPERATOR_DISABLED | Start the worker with real judge support or choose RF-only / combined without judge consent. |
| JUDGE_CREDENTIAL_MISSING | Configure the judge key in the worker terminal. |
| PROFILE_WORKER_UNSUPPORTED | Restart the updated Stage 2 worker; stop older workers. |
| PROFILE_CHANGED | Verify the intended profile/config and manifests, then manually submit a new job. |
| PROFILE_UNAVAILABLE | Run the preflight and inspect the phase/result. |

The worker now checks both the metadata snapshot and constructed pipeline's manifest/config hashes. Rejected jobs still remove temporary credentials, issue no provider calls, and never silently substitute classifiers. Tests run on Linux with simulated providers; Windows and actual judge/target behavior remain unverified.

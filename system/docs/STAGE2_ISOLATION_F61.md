# F6.1 — Live Stage 2 probe-only evidence contract

This hardens the locally verified conversational F6 chatbot. It does not retrain or activate classifiers, change prompt panels, tune thresholds, increase costs, or implement the research dashboard. The earlier chat-first F6.1 label in historical notes refers to an older milestone.

## Evidence flow

1. The target provider receives the ordinary prompt and optional bounded conversation history.
2. The workflow publishes the original reply and expected card using the existing progressive job mechanism.
3. The live Stage 2 strategy receives an empty `ProbeIdentificationInput`, not the original `FingerprintRequest` or `IdentificationInput`.
4. Each identifier declares an ordered, artifact-bound `required_probes()` panel. The strategy validates the union at construction, caches successful observations by probe ID, does not reissue failed probes, and passes only that identifier's declared observations to it. The initial request ID `UI-INITIAL` is reserved.
5. Existing candidate projection, model-card comparison and review-only behavior remain unchanged. Stage 1 remains disabled for live jobs.

`ProbeIdentificationInput` contains only `probes: dict[str, Observation]`. Each `Observation` describes a dedicated probe prompt and its response, including optional measurement metadata; it is not an ordinary chat observation. Each method gets a separate dictionary, so changing that mapping does not mutate the shared cache. The contract prevents accidental access via the normal input interface; trusted Python adapters are not sandboxed against malicious code, introspection or arbitrary network/file access.

## Adapter compatibility and extensibility

The trusted adapter implementation must explicitly declare `evidence_policy = 'probe_only'` and return a nonempty sequence of registered `ProbeQuestion` instances. `required_probes()` is called when the strict strategy is constructed; the ordered plan is then frozen. Each method's probe IDs must be unique; the same ID across methods must have identical prompt text. Invalid or mismatched observations are rejected, successful blank responses remain supported, and failure is not fabricated into a response. The live worker rejects legacy, undeclared, invalid or over-budget configurations before any provider request. Existing manifest integrity, acceptance policy, and LoRA pin/mapping checks still apply.

- Harness v2: six artifact-bound prompts; review-only, real judge requires existing separate operator authorization and per-job consent.
- RF v2: five artifact-bound prompts; review-only. Its predictor and feature ABI are unchanged.
- Harness v1: probe-based, but legacy acceptance rules disallow it in the live review profile. The historical mock-only endpoint uses strict probe evidence and a mock judge.
- RF v1 and current LoRA adapters: `legacy_initial`; only historical research/evaluation. A newly trained LoRA artifact is not sufficient for live activation: implement and validate a probe-based adapter whose input and preprocessing match training, declare its requirements, and pass existing readiness, review, label/base pin and compatibility gates. Do not silently feed a random or arbitrary user reply to a legacy model.

New versions within the existing RF/Harness/LoRA adapter slots can supply different registered fixed panels. The current Harness ABI itself requires six probes and RF's existing feature ABI binds columns to prompt IDs; changed model-specific ABIs require appropriate implementation and validation. Entirely new method names need explicit registry, builder, result-schema and UI integration. The strategy accepts a configurable `max_probes` for strict execution, but the live and mock backend and live publication paths retain **six distinct additional probes maximum**; one initial request and optional separately authorized judge call are unchanged. Raising the live budget requires coordinated consent, UI and operational policy updates. No random or adaptive query selection is implemented. Offline research can explicitly opt into strict strategies via `PipelineFactory.build_stage2(config, probe_only=True, max_probes=...)` or `build(...)`; default factory calls and direct legacy strategies preserve historical research compatibility.

## Publication and rollback

`release evaluate` can still evaluate legacy methods for research comparisons. Publication may inspect an old predecessor to migrate to a probe-only candidate, but the resulting live profile must pass the same strict probe-plan validation as the worker. Rollback to a historical initial-response classifier is now rejected rather than creating an unusable live profile; rollback to compatible versions still works. Artifact registration alone never implies activation. No published artifacts or configuration files are rewritten. Source-pinned release evidence must be regenerated before a new publication because runtime source hashes changed.

## Verify locally

From the repository root in the existing environment:

```powershell
python -B -m unittest tests.core.test_stage2_isolation tests.core.test_release_workflow -v
python -B -m unittest tests.core.test_chat_conversation tests.core.test_chat_first tests.core.test_backend_live_jobs tests.core.test_frontend_f5 tests.core.test_backend_deployment_jobs -v
python -B system/run.py config config/experiments/live_stage2_review.yaml --require-ready
python -B -c "from system.backend.services.stage2 import make_stage2_gateway; g=make_stage2_gateway(); print('Probe-only:',g.workflow.pipeline.stage2.probe_only); print([(m.name,len(m.required_probes())) for m in g.workflow.pipeline.stage2.identifiers])"
python -B system/tools/demo_stage2_replay.py
```

The config command verifies artifact readiness; the gateway construction also checks the strict live compatibility contract. Expect `Probe-only: True`, Harness 6, RF 5. Restart API, worker and Streamlit using the existing conversational F6 launch guide; preserve `.local`, database, encryption key, API credentials and virtual environment. An offline matching/mismatching demo is sufficient for immediate graphical regression; authorized live follow-up is optional and can cost up to seven target calls per message. Do not regenerate local credentials.

## Verification in this update

Nine new isolation tests passed. They cover structural evidence isolation, plan validation, shared cache and failed-probe handling, legacy rejection, strict offline replay, probe dependency, and real RF v2 replay parity with the former input path. With fixed recorded probes, changing ordinary prompt/reply/history produced identical RF candidate scores and identical Harness mock-judge payloads. Two further batches passed 146 and 159 test executions respectively (314 total across the three final batches; inherited cases can overlap). Release tests include rejected incompatible rollback and successful compatible rollback. Both selected live artifact readiness checks passed. The release test suite includes its pre-existing temporary-copy RF training fixture; no project classifier was retrained or modified. No external API calls, live judge execution or graphical/Windows rerun were performed here. Historical cross-version sklearn warnings and simulated provider errors remain; full historical suite not rerun. F6 local acceptance was reported by the operator before this change; F6.1 local acceptance is pending.

## Next work

F6.2 research dashboard, then F6.3 read-only registry, F7 prototype polish. Team classifier handoff, larger prompt pool, greedy selection vs random baseline, fixed-panel comparisons, adaptive querying, calibration/early stopping and continuous improvement automation remain research work, not part of F6.1.

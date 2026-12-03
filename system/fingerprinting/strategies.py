"""Concrete Stage 2 Strategy Design Pattern implementations.

SingleMethodStrategy: force just one identifier (e.g. isolate LoRA).
FallbackStrategy: production LoRA -> Harness -> RF, stop on acceptance.
RunAllStrategy: evaluation-only, run every method and retain every result.

Nothing here loads real model weights or calls external APIs. All dependencies
are supplied by the caller and are mockable.
"""
from __future__ import annotations

from dataclasses import replace
from time import perf_counter
from typing import Sequence

from .progress import emit_progress
from .interfaces import Stage2Identifier, TargetClient
from .schemas import IdentificationInput, ProbeIdentificationInput, IdentificationResult, Observation, ProbeQuestion, Stage2Run


class MissingProbeError(RuntimeError):
    pass


class ReplayTargetClient:
    """Replay prerecorded probe observations. Missing probes are explicit errors."""

    def __init__(self, observations: dict[str, Observation]):
        self.observations = dict(observations)
        self.asked: list[str] = []

    def ask(self, probe):
        self.asked.append(probe.probe_id)
        if probe.probe_id not in self.observations:
            raise MissingProbeError(f"No recorded answer for probe '{probe.probe_id}'")
        observation = self.observations[probe.probe_id]
        if observation.prompt_id is not None and observation.prompt_id != probe.probe_id:
            raise ValueError(f"Recorded observation has wrong prompt_id for '{probe.probe_id}'")
        return observation


def _validate_probe_plan(methods, max_probes):
    """Freeze trusted adapter requirements and validate the union before any calls."""
    if max_probes is not None and (type(max_probes) is not int or max_probes < 1):
        raise ValueError('max_probes must be a positive integer')
    plan = []
    definitions = {}
    for method in methods:
        if getattr(method, 'evidence_policy', None) != 'probe_only':
            raise ValueError(f'{method.name} is not a declared probe-only identifier')
        required = tuple(method.required_probes())
        if not required:
            raise ValueError(f'{method.name} must declare at least one probe')
        seen = set()
        for probe in required:
            if not isinstance(probe, ProbeQuestion) or probe.probe_id == 'UI-INITIAL':
                raise ValueError('Invalid or reserved fingerprinting probe')
            if probe.probe_id in seen:
                raise ValueError('Duplicate probe ID within method')
            seen.add(probe.probe_id)
            if definitions.setdefault(probe.probe_id, probe.prompt_text) != probe.prompt_text:
                raise ValueError('Conflicting probe definitions across methods')
        plan.append(required)
    if max_probes is not None and len(definitions) > max_probes:
        raise ValueError(f'Probe plan exceeds budget of {max_probes} distinct additional probes')
    return tuple(plan)


def _check_observation(probe, obs):
    if (not isinstance(obs, Observation) or obs.prompt_text != probe.prompt_text
            or obs.prompt_id not in (None, probe.probe_id)):
        raise ValueError(f'Observation does not match registered probe {probe.probe_id}')


def _run_methods(methods: Sequence[Stage2Identifier], strategy_name: str,
                 context: IdentificationInput | ProbeIdentificationInput, target_client: TargetClient | None,
                 stop_on_acceptance: bool, plan=None, thresholds=None) -> Stage2Run:
    strict = plan is not None
    if strict and type(context) is not ProbeIdentificationInput:
        raise ValueError('Probe-only strategy requires ProbeIdentificationInput')
    if not strict and not isinstance(context, IdentificationInput):
        raise ValueError('Legacy strategy requires IdentificationInput')
    start = perf_counter()
    attempts: list[IdentificationResult] = []
    probes: dict[str, Observation] = dict(context.probes)
    newly_collected: list[str] = []
    failed: set[str] = set()
    chosen_index: int | None = None
    if strict:
        definitions = {p.probe_id: p for required in plan for p in required}
        for pid, obs in probes.items():
            if pid not in definitions:
                raise ValueError('Unexpected pre-collected probe')
            _check_observation(definitions[pid], obs)

    for index, method in enumerate(methods):
        method_start = perf_counter()
        emit_progress(method.name, "collecting")
        try:
            required = plan[index] if strict else tuple(method.required_probes())
            for probe in required:
                if probe.probe_id not in probes:
                    if target_client is None or probe.probe_id in failed:
                        raise MissingProbeError(f"No available answer for required probe '{probe.probe_id}'")
                    try:
                        obs = target_client.ask(probe)
                        if strict:
                            _check_observation(probe, obs)
                    except Exception:
                        if strict:
                            failed.add(probe.probe_id)
                        raise
                    probes[probe.probe_id] = obs
                    newly_collected.append(probe.probe_id)
            # Strict adapters get only their own declared evidence, never the
            # original observation, conversation, deployment or expected ID.
            if strict:
                per_method_context = ProbeIdentificationInput(
                    probes={p.probe_id: probes[p.probe_id] for p in required})
            else:
                per_method_context = IdentificationInput(
                    initial=context.initial, probes=dict(probes),
                    deployment_id=context.deployment_id, domain=context.domain)
            emit_progress(method.name, "identifying")
            result = method.identify(per_method_context)
            if result.method != method.name:
                raise ValueError(f"{method.name} returned result for method {result.method}")
            if result.duration_ms is None:
                result = replace(result, duration_ms=(perf_counter() - method_start) * 1000)
        except Exception as exc:
            result = IdentificationResult(
                method=method.name, outcome="error", reason=f"{type(exc).__name__}: {exc}",
                duration_ms=(perf_counter() - method_start) * 1000,
                diagnostics={"exception_type": type(exc).__name__})
        if thresholds is not None:
            from .first_pass import apply
            result = apply(result, method.manifest.supported_models, thresholds[index], index == len(methods)-1)
            attempts.append(result)
            if result.diagnostics['sequence_decision'] == 'selected':
                break
            continue
        attempts.append(result)
        if (result.outcome == "identified" and result.accepted_model_id is not None
                and result.handoff_requested is not True and chosen_index is None):
            chosen_index = len(attempts) - 1
            if stop_on_acceptance:
                break

    return Stage2Run(
        strategy=strategy_name, attempts=attempts, selected_attempt_index=chosen_index,
        probe_ids_collected=newly_collected,
        duration_ms=(perf_counter() - start) * 1000)


def _validate_identifiers(identifiers: Sequence[Stage2Identifier]) -> tuple[Stage2Identifier, ...]:
    methods = tuple(identifiers)
    if not methods:
        raise ValueError("Strategy requires at least one identifier")
    names = [m.name for m in methods]
    if len(set(names)) != len(names):
        raise ValueError(f"Duplicate Stage 2 method names: {names}")
    if any(name not in ("lora", "harness", "random_forest") for name in names):
        raise ValueError(f"Invalid Stage 2 method names: {names}")
    return methods


class _MethodStrategy:
    def _initialize(self, identifiers, probe_only, max_probes):
        self.identifiers = _validate_identifiers(identifiers)
        if type(probe_only) is not bool or (max_probes is not None and not probe_only):
            raise ValueError('A probe budget requires probe-only mode')
        self._probe_plan = _validate_probe_plan(self.identifiers, max_probes) if probe_only else None

    @property
    def probe_only(self):
        return self._probe_plan is not None

    def execute(self, context: IdentificationInput | ProbeIdentificationInput,
                target_client: TargetClient | None = None) -> Stage2Run:
        return _run_methods(self.identifiers, self.name, context, target_client,
                            self._stop_on_acceptance, self._probe_plan)


class SingleMethodStrategy(_MethodStrategy):
    _stop_on_acceptance = True

    def __init__(self, identifier: Stage2Identifier, *, probe_only=False, max_probes=None):
        self._initialize([identifier], probe_only, max_probes)
        self.name = f"only_{identifier.name}"


class FallbackStrategy(_MethodStrategy):
    _stop_on_acceptance = True

    def __init__(self, identifiers: Sequence[Stage2Identifier], *, probe_only=False, max_probes=None):
        self._initialize(identifiers, probe_only, max_probes)
        self.name = "fallback_" + "_then_".join(m.name for m in self.identifiers)


class RunAllStrategy(_MethodStrategy):
    """Comparison experiment only. Does not stop on acceptance; first accepted wins."""
    _stop_on_acceptance = False

    def __init__(self, identifiers: Sequence[Stage2Identifier], *, probe_only=False, max_probes=None):
        self._initialize(identifiers, probe_only, max_probes)
        self.name = "compare_all_" + "_".join(m.name for m in self.identifiers)


class FirstPassStrategy(_MethodStrategy):
    """Short-circuit reviewed candidates; no automatic identity acceptance."""
    _stop_on_acceptance = False
    name = 'sequential_threshold'

    def __init__(self, identifiers, thresholds, *, probe_only=False, max_probes=None):
        from .first_pass import ORDER
        if not probe_only:
            raise ValueError('Sequential identification requires independent probes')
        self._initialize(identifiers, probe_only, max_probes)
        if tuple(m.name for m in self.identifiers) != ORDER or len(thresholds)!=3 or any(type(t) not in (float,int) or not 0<=t<=1 for t in thresholds):
            raise ValueError('Invalid first-pass order or threshold')
        self.thresholds=tuple(thresholds)

    def execute(self, context, target_client=None):
        return _run_methods(self.identifiers, self.name, context, target_client, False, self._probe_plan, self.thresholds)

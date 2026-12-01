"""Typed frontend contracts and read-only card lookup helpers for F4.

Cards describe a catalog identity, not proof of fingerprinting. No writes here.
"""
from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator
from system.backend.cards_repository import RepositoryCards


class CardView(BaseModel):
    model_id: str
    status: Literal['available', 'unavailable']
    card: dict[str, Any] | None

    @model_validator(mode='after')
    def check_card(self):
        if self.status == 'available':
            if self.card is None or self.card.get('model_key') != self.model_id:
                raise ValueError('Card does not match model')
            if not isinstance(self.card.get('domains'), list):
                raise ValueError('Invalid card domains')
        elif self.card is not None:
            raise ValueError('Unavailable card must be null')
        return self


class Baseline(BaseModel):
    id: str
    revision: int = Field(ge=1)
    model_id: str
    confirmation_source: Literal['manual_review']
    review_note: str
    confirmed_at: str
    card_status: Literal['available', 'unavailable']
    card_snapshot_sha256: str | None
    card_snapshot: dict[str, Any] | None

    @model_validator(mode='after')
    def check_snapshot(self):
        CardView(model_id=self.model_id, status=self.card_status, card=self.card_snapshot)
        if (self.card_snapshot_sha256 is not None) != (self.card_snapshot is not None):
            raise ValueError('Snapshot digest mismatch')
        return self


class Deployment(BaseModel):
    id: str
    label: str
    provider: Literal['openai', 'anthropic', 'google', 'ollama']
    requested_model_id: str
    created_at: str
    baseline: Baseline | None


class DeploymentList(BaseModel):
    deployments: list[Deployment]


class History(BaseModel):
    deployment_id: str
    history: list[Baseline]


class FieldChange(BaseModel):
    domain: str
    field_id: str
    name: str | None = None
    before_value: Any = None
    after_value: Any = None
    before_missing: bool
    after_missing: bool
    value_changed: bool
    source_changed: bool
    before_source: Any = None
    after_source: Any = None


class CardComparison(BaseModel):
    status: Literal['compared', 'card_unavailable', 'not_comparable']
    changes: list[FieldChange]


class ReviewedChanges(BaseModel):
    deployment_id: str
    status: Literal['no_baseline', 'no_previous_baseline', 'manual_reviewed_comparison']
    before_model_id: str | None
    after_model_id: str | None
    before_family_id: str | None
    after_family_id: str | None
    identity_change: bool | None
    family_change: bool | None
    before_revision: int | None = None
    after_revision: int | None = None
    card_comparison: CardComparison
    evidence_status: Literal['manual_reviewed_history_only']


def candidate_ids(view):
    """Ignore mock, error, abstained and unconfigured methods."""
    return sorted({r['candidate_model_id'] for r in view.get('method_candidates', [])
                   if r.get('status') == 'candidate' and r.get('candidate_model_id')})


def candidate_relation(view):
    """Descriptive evidence only, never a change or confirmation decision."""
    ids = candidate_ids(view)
    prior = (view.get('baseline') or {}).get('model_id')
    unseen = any(r.get('status')=='unseen' for r in view.get('method_candidates', []))
    if unseen:
        return 'disagreement' if ids else 'insufficient_evidence'
    if not prior or not ids:
        return 'insufficient_evidence'
    if len(ids) != 1:
        return 'disagreement'
    return 'matches_baseline' if ids[0] == prior else 'potential_mismatch'


def local_card(model_id, *, catalog, repository=None):
    if not catalog.has(model_id):
        raise ValueError('Unknown catalog identity')
    card = (repository or RepositoryCards()).get(model_id)
    return CardView(model_id=model_id, status='available' if card is not None else 'unavailable',
                    card=card).model_dump(mode='json')

"""FastAPI router for `/v1/learning` proposals, consent, and deletion.

Callers: apps.api.app_factory, Web settings/learning UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.learning import (
    LearningConsent,
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)

router = APIRouter(prefix="/v1/learning", tags=["learning"])


class ProposalCreateIn(BaseModel):
    """Payload to enqueue a new learning proposal for user review."""

    kind: LearningProposalKind
    title: str = Field(min_length=2, max_length=160)
    body_ref: str = Field(min_length=2, max_length=256)
    source_runs: list[str] = Field(default_factory=list, max_length=64)
    eval_delta: float = Field(default=0.0, ge=-1.0, le=1.0)
    summary: str = Field(default="", max_length=1000)


class ProposalDecisionIn(BaseModel):
    """Payload to approve, edit, or reject a learning proposal."""

    action: Literal["approve", "reject", "edit"]
    title: str | None = Field(default=None, min_length=2, max_length=160)
    summary: str | None = Field(default=None, max_length=1000)


class ConsentUpdateIn(BaseModel):
    """Payload to update per-user learning consent policy."""

    enabled: bool
    allow_skills: bool = False
    allow_playbooks: bool = False
    allow_lessons: bool = False
    allow_macros: bool = False


def _get_proposals_store(request: Request) -> dict[str, LearningProposal]:
    store = _state_attr(request, "learning_proposals_store")
    if isinstance(store, dict):
        return store
    created: dict[str, LearningProposal] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.learning_proposals_store = created
    return created


def _get_consent_store(request: Request) -> dict[str, LearningConsent]:
    store = _state_attr(request, "learning_consent_store")
    if isinstance(store, dict):
        return store
    created: dict[str, LearningConsent] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.learning_consent_store = created
    return created


def _require_owned_proposal(
    store: dict[str, LearningProposal], proposal_id: str, owner_id: str
) -> LearningProposal:
    prop = store.get(proposal_id)
    if prop is None or prop.owner_id != owner_id:
        raise AppError(ErrorCode.NOT_FOUND_FILE, "Learning proposal not found")
    return prop


@router.get("/proposals")
def list_proposals(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    proposals: Annotated[dict[str, LearningProposal], Depends(_get_proposals_store)],
) -> dict[str, Any]:
    """List learning proposals owned by the authenticated user."""
    items = [
        p.model_dump(mode="json")
        for p in proposals.values()
        if p.owner_id == user.id and p.status != LearningProposalStatus.forgotten
    ]
    return {"proposals": items}


@router.post("/proposals")
def create_proposal(
    body: ProposalCreateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    proposals: Annotated[dict[str, LearningProposal], Depends(_get_proposals_store)],
    consents: Annotated[dict[str, LearningConsent], Depends(_get_consent_store)],
) -> dict[str, Any]:
    """Create a pending learning proposal if user consent is enabled."""
    consent = consents.get(user.id) or LearningConsent(owner_id=user.id, enabled=False)
    if not consent.enabled:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Learning consent is disabled; proposals cannot be created.",
        )

    prop = LearningProposal(
        owner_id=user.id,
        kind=body.kind,
        title=body.title,
        body_ref=body.body_ref,
        source_runs=body.source_runs,
        eval_delta=body.eval_delta,
        summary=body.summary,
        status=LearningProposalStatus.pending,
    )
    proposals[prop.proposal_id] = prop
    return prop.model_dump(mode="json")


@router.post("/proposals/{proposal_id}/decide")
def decide_proposal(
    proposal_id: str,
    body: ProposalDecisionIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    proposals: Annotated[dict[str, LearningProposal], Depends(_get_proposals_store)],
) -> dict[str, Any]:
    """Approve, edit, or reject an owned learning proposal."""
    prop = _require_owned_proposal(proposals, proposal_id, user.id)
    now = datetime.now(UTC)

    if body.action == "approve":
        updated = prop.model_copy(
            update={
                "status": LearningProposalStatus.approved,
                "decided_at": now,
            }
        )
    elif body.action == "reject":
        updated = prop.model_copy(
            update={
                "status": LearningProposalStatus.rejected,
                "decided_at": now,
            }
        )
    else:
        updated = prop.model_copy(
            update={
                "title": body.title if body.title is not None else prop.title,
                "summary": body.summary if body.summary is not None else prop.summary,
                "status": LearningProposalStatus.edited,
            }
        )

    proposals[proposal_id] = updated
    return updated.model_dump(mode="json")


@router.get("/consent")
def get_consent(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    consents: Annotated[dict[str, LearningConsent], Depends(_get_consent_store)],
) -> dict[str, Any]:
    """Return current learning consent policy for the authenticated user."""
    consent = consents.get(user.id) or LearningConsent(owner_id=user.id, enabled=False)
    return consent.model_dump(mode="json")


@router.put("/consent")
def update_consent(
    body: ConsentUpdateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    consents: Annotated[dict[str, LearningConsent], Depends(_get_consent_store)],
    proposals: Annotated[dict[str, LearningProposal], Depends(_get_proposals_store)],
) -> dict[str, Any]:
    """Update learning consent; disabling stops new proposals immediately."""
    consent = LearningConsent(
        owner_id=user.id,
        enabled=body.enabled,
        allow_skills=body.allow_skills if body.enabled else False,
        allow_playbooks=body.allow_playbooks if body.enabled else False,
        allow_lessons=body.allow_lessons if body.enabled else False,
        allow_macros=body.allow_macros if body.enabled else False,
        updated_at=datetime.now(UTC),
    )
    consents[user.id] = consent

    if not body.enabled:
        for pid, prop in list(proposals.items()):
            if (
                prop.owner_id == user.id
                and prop.status == LearningProposalStatus.pending
            ):
                proposals[pid] = prop.model_copy(
                    update={
                        "status": LearningProposalStatus.rejected,
                        "decided_at": datetime.now(UTC),
                    }
                )

    return consent.model_dump(mode="json")


@router.delete("/{proposal_id}")
def delete_proposal(
    proposal_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    proposals: Annotated[dict[str, LearningProposal], Depends(_get_proposals_store)],
) -> dict[str, Any]:
    """Forget/delete an owned learning proposal."""
    prop = _require_owned_proposal(proposals, proposal_id, user.id)
    proposals[proposal_id] = prop.model_copy(
        update={
            "status": LearningProposalStatus.forgotten,
            "decided_at": datetime.now(UTC),
        }
    )
    return {"deleted": True, "proposal_id": proposal_id}


__all__ = [
    "ConsentUpdateIn",
    "ProposalCreateIn",
    "ProposalDecisionIn",
    "router",
]

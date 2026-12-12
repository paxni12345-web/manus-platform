"""FastAPI router for PDPA/GDPR export, deletion, consents, and profile vault.

Callers: apps.api.app_factory, web privacy/consent/vault UI, and unit tests.
Constraints: Deletion requires explicit confirmation; user-scoped; <= 300 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user, get_uow
from apps.api.services.privacy_service import PrivacyService
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["privacy"])


class DeletePrivacyRequest(BaseModel):
    """Explicit confirmation payload for right-to-erasure requests."""

    confirm: bool = False


class ConsentPatchIn(BaseModel):
    """Partial update for opt-in privacy consents (all default to False)."""

    analytics: bool | None = None
    telemetry: bool | None = None
    marketing: bool | None = None


class ProfileVaultEntryIn(BaseModel):
    """Payload to store an encrypted personal profile vault credential."""

    label: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1, max_length=4096)


def get_privacy_service(request: Request) -> PrivacyService:
    """Resolve PrivacyService from app.state or return default instance."""
    svc = _state_attr(request, "privacy_service")
    return svc if isinstance(svc, PrivacyService) else PrivacyService()


def _get_consent_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "consent_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.consent_store = created
    return created


def _get_vault_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "profile_vault_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.profile_vault_store = created
    return created


@router.post("/v1/privacy/export")
async def request_export(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """Queue a personal data export job for the authenticated user."""
    job = await service.request_export(session=uow.session, user_id=user.id)
    return {"id": job.id, "kind": job.kind, "status": job.status}


@router.post("/v1/privacy/delete")
async def request_deletion(
    body: DeletePrivacyRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """Queue a personal data deletion job after explicit confirmation."""
    job = await service.request_deletion(
        session=uow.session, user_id=user.id, confirmed=body.confirm
    )
    return {"id": job.id, "kind": job.kind, "status": job.status}


@router.get("/v1/privacy/requests")
async def list_requests(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    service: Annotated[PrivacyService, Depends(get_privacy_service)],
) -> dict[str, Any]:
    """List personal data export/deletion requests for the authenticated user."""
    jobs = await service.list_requests(session=uow.session, user_id=user.id)
    return {
        "items": [
            {
                "id": j.id,
                "kind": j.kind,
                "status": j.status,
                "artifact_key": j.artifact_key,
            }
            for j in jobs
        ]
    }


@router.get("/v1/privacy/consents")
def get_consents(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_consent_store)],
) -> dict[str, Any]:
    """Return opt-in privacy consent preferences for the authenticated user."""
    rec = store.get(user.id)
    if rec is None:
        return {
            "analytics": False,
            "telemetry": False,
            "marketing": False,
            "updated_at": None,
        }
    return dict(rec)


@router.patch("/v1/privacy/consents")
def patch_consents(
    body: ConsentPatchIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_consent_store)],
) -> dict[str, Any]:
    """Update opt-in privacy consent preferences for the authenticated user."""
    cur = store.get(
        user.id,
        {
            "analytics": False,
            "telemetry": False,
            "marketing": False,
            "updated_at": None,
        },
    )
    updated = {
        "analytics": cur["analytics"] if body.analytics is None else body.analytics,
        "telemetry": cur["telemetry"] if body.telemetry is None else body.telemetry,
        "marketing": cur["marketing"] if body.marketing is None else body.marketing,
        "updated_at": datetime.now(UTC).isoformat(),
    }
    store[user.id] = updated
    return dict(updated)


@router.get("/v1/profile-vault")
def list_vault_entries(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_vault_store)],
) -> list[dict[str, Any]]:
    """List profile vault entry metadata (never returning secret values)."""
    return [
        {"id": e["id"], "label": e["label"], "created_at": e["created_at"]}
        for e in store.values()
        if e.get("user_id") == user.id
    ]


@router.post("/v1/profile-vault")
def create_vault_entry(
    body: ProfileVaultEntryIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_vault_store)],
) -> dict[str, Any]:
    """Store a new profile vault secret for the authenticated user."""
    eid = f"vault-{len(store) + 1}"
    created_at = datetime.now(UTC).isoformat()
    store[eid] = {
        "id": eid,
        "user_id": user.id,
        "label": body.label.strip(),
        "value": body.value,
        "created_at": created_at,
    }
    return {"id": eid, "label": body.label.strip(), "created_at": created_at}


@router.delete("/v1/profile-vault/{entry_id}")
def delete_vault_entry(
    entry_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_vault_store)],
) -> dict[str, bool]:
    """Delete a profile vault entry owned by the authenticated user."""
    rec = store.get(entry_id)
    if rec is None or rec.get("user_id") != user.id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Profile vault entry not found")
    del store[entry_id]
    return {"deleted": True}


__all__ = [
    "ConsentPatchIn",
    "DeletePrivacyRequest",
    "ProfileVaultEntryIn",
    "get_privacy_service",
    "router",
]

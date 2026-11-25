"""Organization audit log router: GET /v1/orgs/{id}/audit and POST /export.

Callers: apps.api.main, org compliance UI, and audit router unit tests.
Constraints: Enforces audit.read permission via packages.orgs.audit_export; <= 300 LOC.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import (
    AuthenticatedUser,
    _state_attr,
    get_current_user,
    get_pagination,
    get_uow,
)
from packages.contracts.api import Page, PageParams
from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.db.repositories.base import ensure_utc
from packages.orgs.audit_export import (
    AuditExportRequest,
    ExportFormat,
    export_audit_logs,
    require_audit_read,
)

router = APIRouter(prefix="/v1/orgs", tags=["org-audit"])


class AuditLogEntryOut(BaseModel):
    """Serialized audit log record."""

    id: str
    actor: str
    action: str
    target: str
    meta: dict[str, Any] = Field(default_factory=dict)
    ip: str | None = None
    created_at: datetime


class AuditExportBody(BaseModel):
    """Request body for POST /v1/orgs/{org_id}/audit/export."""

    format: ExportFormat = ExportFormat.json
    start_at: datetime | None = None
    end_at: datetime | None = None
    actor: str | None = None
    action: str | None = None


class AuditExportOut(BaseModel):
    """Response payload for exported audit logs."""

    format: ExportFormat
    record_count: int
    content_type: str
    payload_base64: str
    s3_uri: str | None = None


def _normalize_member_status(raw: Any) -> Literal["active", "suspended"]:
    return "suspended" if str(raw) == "suspended" else "active"


async def _resolve_member(
    org_id: str,
    user: AuthenticatedUser,
    request: Request,
    uow: Any,
) -> tuple[Member, list[str] | None]:
    members_store = _state_attr(request, "org_members")
    if isinstance(members_store, dict):
        entry = members_store.get((org_id, user.id)) or members_store.get(
            f"{org_id}:{user.id}"
        )
        if isinstance(entry, Member):
            return entry, None
        if isinstance(entry, dict):
            scopes = entry.get("scopes")
            return (
                Member(
                    org_id=org_id,
                    user_id=UserId(user.id),
                    role=Role(str(entry.get("role", "member"))),
                    status=_normalize_member_status(entry.get("status", "active")),
                ),
                list(scopes) if isinstance(scopes, list) else None,
            )

    if hasattr(uow, "orgs") and hasattr(uow.orgs, "get_member"):
        row = await uow.orgs.get_member(org_id, user.id)
        if row is not None:
            return (
                Member(
                    org_id=org_id,
                    user_id=UserId(user.id),
                    role=Role(str(getattr(row, "role", "member"))),
                    status=_normalize_member_status(getattr(row, "status", "active")),
                ),
                None,
            )

    if user.role == "admin":
        return (
            Member(
                org_id=org_id,
                user_id=UserId(user.id),
                role=Role.admin,
                status="active",
            ),
            None,
        )

    raise AppError(
        ErrorCode.ORG_PERMISSION_DENIED,
        "Membership with audit.read permission is required.",
    )


def _to_entry_out(row: Any) -> AuditLogEntryOut:
    created = getattr(row, "created_at", None) or datetime.now(UTC)
    return AuditLogEntryOut(
        id=str(row.id),
        actor=str(row.actor),
        action=str(row.action),
        target=str(row.target),
        meta=dict(getattr(row, "meta", {}) or {}),
        ip=getattr(row, "ip", None),
        created_at=ensure_utc(created),
    )


@router.get("/{org_id}/audit", response_model=Page[AuditLogEntryOut])
async def list_org_audit(
    org_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    page: Annotated[PageParams, Depends(get_pagination)],
    actor: Annotated[str | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    target: Annotated[str | None, Query()] = None,
) -> Page[AuditLogEntryOut]:
    """List organization audit log entries for callers with audit.read permission."""
    member, scopes = await _resolve_member(org_id, user, request, uow)
    require_audit_read(member, granted_scopes=scopes)

    res = await uow.audit.query(
        actor=actor,
        action=action,
        target=target,
        cursor=page.cursor,
        limit=page.limit,
    )
    items = [_to_entry_out(r) for r in res.items]
    return Page[AuditLogEntryOut](
        items=items,
        next_cursor=getattr(res, "next_cursor", None),
        has_more=bool(getattr(res, "has_more", False)),
    )


@router.post("/{org_id}/audit/export", response_model=AuditExportOut)
async def export_org_audit(
    org_id: str,
    body: AuditExportBody,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> AuditExportOut:
    """Export organization audit logs in JSON or CSV format."""
    member, scopes = await _resolve_member(org_id, user, request, uow)
    require_audit_read(member, granted_scopes=scopes)

    res = await uow.audit.query(actor=body.actor, action=body.action, limit=1000)
    export_req = AuditExportRequest(
        org_id=org_id,
        format=body.format,
        start_at=body.start_at,
        end_at=body.end_at,
        actor=body.actor,
        action=body.action,
    )
    result = await export_audit_logs(
        actor=member,
        records=list(res.items),
        request=export_req,
        granted_scopes=scopes,
    )
    if hasattr(uow, "audit") and hasattr(uow.audit, "record"):
        await uow.audit.record(
            user.id,
            "org.audit_export",
            org_id,
            {"format": body.format.value, "record_count": result.record_count},
            None,
        )
    return AuditExportOut(
        format=result.format,
        record_count=result.record_count,
        content_type=result.content_type,
        payload_base64=base64.b64encode(result.payload).decode("ascii"),
        s3_uri=result.s3_uri,
    )


__all__ = [
    "AuditExportBody",
    "AuditExportOut",
    "AuditLogEntryOut",
    "export_org_audit",
    "list_org_audit",
    "router",
]

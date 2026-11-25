"""Organization audit log export (CSV, JSON, and optional S3 upload).

Callers: apps/api/routers/orgs.py, admin/compliance export jobs, unit tests.
Constraints: Enforces audit.read (owner/admin) permission; exports all matching records.
"""

from __future__ import annotations

import csv
import inspect
import io
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission, Role
from packages.orgs.rbac import has_permission


class ExportFormat(StrEnum):
    """Supported audit log export formats."""

    csv = "csv"
    json = "json"


class AuditRecordLike(Protocol):
    """Structural protocol for audit log ORM models or DTOs."""

    id: str
    actor: str
    action: str
    target: str
    meta: dict[str, Any]
    ip: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AuditExportResult:
    """Result of an audit log export operation."""

    format: ExportFormat
    record_count: int
    payload: bytes
    content_type: str
    s3_uri: str | None = None


class AuditExportRequest(BaseModel):
    """Parameters controlling audit log export range and format."""

    org_id: str = Field(min_length=1)
    format: ExportFormat = ExportFormat.json
    start_at: datetime | None = None
    end_at: datetime | None = None
    actor: str | None = None
    action: str | None = None


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def require_audit_read(
    actor: Member,
    *,
    granted_scopes: Iterable[str] | None = None,
) -> None:
    """Verify the caller has `audit.read` (owner/admin or explicit scope)."""
    if actor.status != "active":
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Inactive member cannot export audit logs.",
        )
    if granted_scopes is not None and "audit.read" in set(granted_scopes):
        return
    if actor.role in {Role.owner, Role.admin} and has_permission(
        actor, Permission.org_read
    ):
        return
    raise AppError(
        ErrorCode.ORG_PERMISSION_DENIED,
        f"Role {actor.role.value} lacks audit.read permission.",
    )


def _filter_records(
    records: Sequence[AuditRecordLike],
    req: AuditExportRequest,
) -> list[AuditRecordLike]:
    start = _ensure_utc(req.start_at) if req.start_at is not None else None
    end = _ensure_utc(req.end_at) if req.end_at is not None else None
    matched: list[AuditRecordLike] = []
    for rec in records:
        ts = _ensure_utc(rec.created_at)
        if start is not None and ts < start:
            continue
        if end is not None and ts > end:
            continue
        if req.actor is not None and rec.actor != req.actor:
            continue
        if req.action is not None and rec.action != req.action:
            continue
        matched.append(rec)
    matched.sort(key=lambda r: (_ensure_utc(r.created_at), r.id))
    return matched


def _serialize_json(records: Sequence[AuditRecordLike]) -> bytes:
    rows = [
        {
            "id": rec.id,
            "actor": rec.actor,
            "action": rec.action,
            "target": rec.target,
            "meta": dict(rec.meta),
            "ip": rec.ip,
            "created_at": _ensure_utc(rec.created_at).isoformat(),
        }
        for rec in records
    ]
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _serialize_csv(records: Sequence[AuditRecordLike]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["id", "actor", "action", "target", "ip", "created_at", "meta"])
    for rec in records:
        writer.writerow(
            [
                rec.id,
                rec.actor,
                rec.action,
                rec.target,
                rec.ip or "",
                _ensure_utc(rec.created_at).isoformat(),
                json.dumps(dict(rec.meta), ensure_ascii=False, sort_keys=True),
            ]
        )
    return buf.getvalue().encode("utf-8")


async def export_audit_logs(
    *,
    actor: Member,
    records: Sequence[AuditRecordLike],
    request: AuditExportRequest,
    granted_scopes: Iterable[str] | None = None,
    s3_client: Any = None,
    s3_bucket: str | None = None,
    s3_key: str | None = None,
) -> AuditExportResult:
    """Export all matching audit log records as CSV/JSON and optionally upload to S3."""
    require_audit_read(actor, granted_scopes=granted_scopes)
    if (
        request.start_at is not None
        and request.end_at is not None
        and _ensure_utc(request.start_at) > _ensure_utc(request.end_at)
    ):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "start_at must be earlier than or equal to end_at.",
        )

    filtered = _filter_records(records, request)
    if request.format == ExportFormat.csv:
        payload = _serialize_csv(filtered)
        content_type = "text/csv; charset=utf-8"
    else:
        payload = _serialize_json(filtered)
        content_type = "application/json; charset=utf-8"

    s3_uri: str | None = None
    if s3_client is not None:
        if not s3_bucket or not s3_key:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "s3_bucket and s3_key are required when uploading audit export to S3.",
            )
        put_fn = getattr(s3_client, "put_object", None)
        if not callable(put_fn):
            raise AppError(
                ErrorCode.INTERNAL_ERROR,
                "Configured S3 client does not support put_object.",
            )
        res = put_fn(
            Bucket=s3_bucket,
            Key=s3_key,
            Body=payload,
            ContentType=content_type,
        )
        if inspect.isawaitable(res):
            await res
        s3_uri = f"s3://{s3_bucket}/{s3_key}"

    return AuditExportResult(
        format=request.format,
        record_count=len(filtered),
        payload=payload,
        content_type=content_type,
        s3_uri=s3_uri,
    )


__all__ = [
    "AuditExportRequest",
    "AuditExportResult",
    "AuditRecordLike",
    "ExportFormat",
    "export_audit_logs",
    "require_audit_read",
]

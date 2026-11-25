"""Unit tests for packages/orgs/audit_export.py."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.audit_export import (
    AuditExportRequest,
    ExportFormat,
    export_audit_logs,
)


@dataclass
class _AuditEntry:
    id: str
    actor: str
    action: str
    target: str
    meta: dict[str, Any]
    ip: str | None
    created_at: datetime


def _sample_records() -> list[_AuditEntry]:
    base = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
    return [
        _AuditEntry(
            id="01A",
            actor="user-1",
            action="sso.login",
            target="org-1",
            meta={"provider": "oidc"},
            ip="10.0.0.1",
            created_at=base,
        ),
        _AuditEntry(
            id="01B",
            actor="user-2",
            action="scim.user.deactivate",
            target="user-9",
            meta={"reason": "offboarded"},
            ip="10.0.0.2",
            created_at=base + timedelta(hours=1),
        ),
        _AuditEntry(
            id="01C",
            actor="user-1",
            action="policy.update",
            target="org-1",
            meta={"version": 2},
            ip=None,
            created_at=base + timedelta(days=2),
        ),
    ]


@pytest.mark.asyncio
async def test_export_audit_logs_includes_all_matching_records_json_and_csv() -> None:
    admin = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-admin"),
        role=Role.admin,
        status="active",
    )
    records = _sample_records()

    json_res = await export_audit_logs(
        actor=admin,
        records=records,
        request=AuditExportRequest(org_id="org-1", format=ExportFormat.json),
    )
    assert json_res.record_count == 3
    parsed = json.loads(json_res.payload.decode("utf-8"))
    assert [row["id"] for row in parsed] == ["01A", "01B", "01C"]

    csv_res = await export_audit_logs(
        actor=admin,
        records=records,
        request=AuditExportRequest(
            org_id="org-1",
            format=ExportFormat.csv,
            start_at=datetime(2026, 11, 1, 11, 0, tzinfo=UTC),
            end_at=datetime(2026, 11, 1, 14, 0, tzinfo=UTC),
        ),
    )
    assert csv_res.record_count == 2
    rows = list(csv.reader(io.StringIO(csv_res.payload.decode("utf-8"))))
    assert len(rows) == 3  # header + 2 records
    assert rows[1][0] == "01A"
    assert rows[2][0] == "01B"


@pytest.mark.asyncio
async def test_export_audit_logs_uploads_to_s3_when_configured() -> None:
    owner = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-owner"),
        role=Role.owner,
        status="active",
    )
    s3 = AsyncMock()
    res = await export_audit_logs(
        actor=owner,
        records=_sample_records(),
        request=AuditExportRequest(org_id="org-1", format=ExportFormat.json),
        s3_client=s3,
        s3_bucket="audit-exports",
        s3_key="org-1/2026-11.json",
    )
    assert res.s3_uri == "s3://audit-exports/org-1/2026-11.json"
    s3.put_object.assert_awaited_once()


@pytest.mark.asyncio
async def test_export_audit_logs_denies_unauthorized_member() -> None:
    viewer = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-viewer"),
        role=Role.viewer,
        status="active",
    )
    with pytest.raises(AppError) as exc:
        await export_audit_logs(
            actor=viewer,
            records=_sample_records(),
            request=AuditExportRequest(org_id="org-1", format=ExportFormat.json),
        )
    assert exc.value.code == ErrorCode.ORG_PERMISSION_DENIED

    member = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-member"),
        role=Role.member,
        status="active",
    )
    with pytest.raises(AppError) as exc2:
        await export_audit_logs(
            actor=member,
            records=_sample_records(),
            request=AuditExportRequest(org_id="org-1", format=ExportFormat.csv),
        )
    assert exc2.value.code == ErrorCode.ORG_PERMISSION_DENIED

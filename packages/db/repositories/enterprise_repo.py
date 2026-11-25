"""Async repository for enterprise governance, DLP, legal holds, compliance, and SIEM.

Callers: Enterprise API routers, workers, and middleware.
Constraints: Strictly org-scoped queries; supports PG RLS session context; <= 280 LOC.
"""

from __future__ import annotations

from typing import Any, TypeVar, cast

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.base import Base
from packages.db.models.approval_workflow import ApprovalRequestMultiModel
from packages.db.models.compliance_evidence import ComplianceEvidenceModel
from packages.db.models.dlp_policy import DlpFindingModel, DlpPolicyModel
from packages.db.models.key_config import OrgKeyConfigModel
from packages.db.models.legal_hold import HoldCustodianModel, LegalHoldModel
from packages.db.models.session_policy import OrgIpAllowlistModel, OrgSessionPolicyModel
from packages.db.models.siem_config import SiemConfigModel
from packages.db.repositories.base import BaseRepo, is_postgresql

_M = TypeVar("_M", bound=Base)


class EnterpriseRepository:
    """Org-scoped CRUD repository for all enterprise governance tables."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_org_context(
        self, org_id: str | None, *, bypass_rls: bool = False
    ) -> None:
        """Bind PG RLS session variables when running against PostgreSQL."""
        if not is_postgresql(self.session):
            return
        for k, v in (
            ("app.current_org_id", org_id or ""),
            ("app.bypass_rls", "true" if bypass_rls else "false"),
        ):
            await self.session.execute(
                text(f"SELECT set_config('{k}', :val, true)"), {"val": v}
            )

    async def _one(self, model: type[_M], org_id: str) -> _M | None:
        org_col: Any = cast(Any, model).org_id
        return await self.session.scalar(select(model).where(org_col == org_id))

    async def _list_org(
        self, model: type[_M], org_id: str, order_col: Any, *, limit: int | None = None
    ) -> list[_M]:
        org_col: Any = cast(Any, model).org_id
        return await BaseRepo(self.session, model).list(
            org_col == org_id, order_by=(order_col.desc(),), limit=limit
        )

    async def _add(self, model: type[_M], org_id: str, **fields: Any) -> _M:
        return await BaseRepo(self.session, model).add(
            model(id=new_ulid(), org_id=org_id, **fields)
        )

    async def _upsert_org(
        self, model: type[_M], org_id: str, fields: dict[str, Any]
    ) -> _M:
        existing = await self._one(model, org_id)
        if existing is None:
            return await self._add(model, org_id, **fields)
        for k, v in fields.items():
            setattr(existing, k, v)
        if hasattr(existing, "updated_at"):
            cast(Any, existing).updated_at = utc_now()
        await self.session.flush()
        return existing

    async def get_dlp_policy(self, org_id: str) -> DlpPolicyModel | None:
        """Return the DLP policy for `org_id` or None."""
        return await self._one(DlpPolicyModel, org_id)

    async def upsert_dlp_policy(
        self, org_id: str, policy: dict[str, Any], *, updated_by: str
    ) -> DlpPolicyModel:
        """Create or increment-version the DLP policy for `org_id`."""
        prev = await self.get_dlp_policy(org_id)
        ver = (prev.version + 1) if prev is not None else 1
        fields = {"policy": policy, "version": ver, "updated_by": updated_by}
        return await self._upsert_org(DlpPolicyModel, org_id, fields)

    async def record_dlp_finding(self, org_id: str, **fields: Any) -> DlpFindingModel:
        """Persist redacted DLP finding metadata (never raw sensitive values)."""
        return await self._add(
            DlpFindingModel,
            org_id,
            scan_point=fields["scan_point"],
            type=fields["finding_type"],
            action=fields["action"],
            ref_hash=fields["ref_hash"],
            created_at=utc_now(),
        )

    async def list_dlp_findings(
        self, org_id: str, *, limit: int = 50
    ) -> list[DlpFindingModel]:
        """List recent DLP findings scoped to `org_id`."""
        return await self._list_org(
            DlpFindingModel, org_id, DlpFindingModel.created_at, limit=limit
        )

    async def create_legal_hold(self, org_id: str, **fields: Any) -> LegalHoldModel:
        """Create an active legal hold and optional custodian records."""
        now = utc_now()
        hold = await self._add(
            LegalHoldModel,
            org_id,
            scope=fields["scope"],
            state="active",
            created_by=fields["created_by"],
            created_at=now,
        )
        for cid in fields.get("custodians") or []:
            await self._add(
                HoldCustodianModel,
                org_id,
                hold_id=hold.id,
                custodian_id=cid,
                created_at=now,
            )
        return hold

    async def list_legal_holds(self, org_id: str) -> list[LegalHoldModel]:
        """List all legal holds scoped to `org_id`."""
        return await self._list_org(LegalHoldModel, org_id, LegalHoldModel.created_at)

    async def release_legal_hold(self, org_id: str, hold_id: str) -> LegalHoldModel:
        """Release an active legal hold owned by `org_id`."""
        hold = await self.session.scalar(
            select(LegalHoldModel).where(
                LegalHoldModel.id == hold_id, LegalHoldModel.org_id == org_id
            )
        )
        if hold is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Legal hold '{hold_id}' not found in org '{org_id}'.",
            )
        hold.state, hold.released_at = "released", utc_now()
        await self.session.flush()
        return hold

    async def append_evidence(
        self, org_id: str, **fields: Any
    ) -> ComplianceEvidenceModel:
        """Append a signed compliance evidence record."""
        return await self._add(
            ComplianceEvidenceModel,
            org_id,
            control_id=fields["control_id"],
            result=fields["result"],
            evidence_key=fields["evidence_key"],
            signed_at=fields["signed_at"],
            hash=fields["sha256_hash"],
            created_at=utc_now(),
        )

    async def list_evidence(
        self, org_id: str, *, control_id: str | None = None
    ) -> list[ComplianceEvidenceModel]:
        """List compliance evidence scoped to `org_id`."""
        criteria = [ComplianceEvidenceModel.org_id == org_id]
        if control_id is not None:
            criteria.append(ComplianceEvidenceModel.control_id == control_id)
        return await BaseRepo(self.session, ComplianceEvidenceModel).list(
            *criteria, order_by=(ComplianceEvidenceModel.signed_at.desc(),)
        )

    async def get_key_config(self, org_id: str) -> OrgKeyConfigModel | None:
        """Return BYOK key config for `org_id` or None."""
        return await self._one(OrgKeyConfigModel, org_id)

    async def upsert_key_config(
        self, org_id: str, *, provider: str, key_ref: str, state: str = "active"
    ) -> OrgKeyConfigModel:
        """Create or update BYOK key config for `org_id`."""
        ts = (
            {"rotated_at": utc_now()}
            if state == "active"
            else ({"revoked_at": utc_now()} if state == "revoked" else {})
        )
        return await self._upsert_org(
            OrgKeyConfigModel,
            org_id,
            {"provider": provider, "key_ref": key_ref, "state": state, **ts},
        )

    async def upsert_siem_config(self, org_id: str, **fields: Any) -> SiemConfigModel:
        """Create or update SIEM config for `org_id`."""
        data = {
            "type": fields.get("siem_type", fields.get("type", "")),
            "endpoint": fields["endpoint"],
            "secret_ref": fields["secret_ref"],
            "filters": fields.get("filters") or {},
            "enabled": fields.get("enabled", True),
        }
        return await self._upsert_org(SiemConfigModel, org_id, data)

    async def upsert_session_policy(
        self, org_id: str, policy: dict[str, Any]
    ) -> OrgSessionPolicyModel:
        """Create or update session policy for `org_id`."""
        return await self._upsert_org(OrgSessionPolicyModel, org_id, {"policy": policy})

    async def upsert_ip_allowlist(
        self, org_id: str, **fields: Any
    ) -> OrgIpAllowlistModel:
        """Create or update IP allowlist for `org_id`."""
        data = {
            "cidrs": fields["cidrs"],
            "trust_proxy_headers": fields.get("trust_proxy_headers", False),
            "recovery_bypass_enabled": fields.get("recovery_bypass_enabled", True),
        }
        return await self._upsert_org(OrgIpAllowlistModel, org_id, data)

    async def create_approval_request(
        self, org_id: str, **fields: Any
    ) -> ApprovalRequestMultiModel:
        """Create a multi-approver governance request."""
        return await self._add(
            ApprovalRequestMultiModel,
            org_id,
            action=fields["action"],
            requested_by=fields["requested_by"],
            required=fields.get("required", 2),
            approvals=[],
            state="pending",
            expires_at=fields.get("expires_at"),
        )

    async def approve_request(
        self, org_id: str, request_id: str, *, approver_id: str
    ) -> ApprovalRequestMultiModel:
        """Record an approval from `approver_id`; requester cannot self-approve."""
        req = await self.session.scalar(
            select(ApprovalRequestMultiModel).where(
                ApprovalRequestMultiModel.id == request_id,
                ApprovalRequestMultiModel.org_id == org_id,
            )
        )
        if req is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Approval request '{request_id}' not found in org '{org_id}'.",
            )
        if req.requested_by == approver_id:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "Requester cannot approve their own request.",
            )
        if approver_id not in req.approvals:
            req.approvals = [*req.approvals, approver_id]
        if len(req.approvals) >= req.required:
            req.state = "approved"
        req.updated_at = utc_now()
        await self.session.flush()
        return req


__all__ = ["EnterpriseRepository"]

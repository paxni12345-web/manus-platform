"""Enterprise governance, DLP, legal hold, compliance, BYOK, and SIEM contracts."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DlpAction(StrEnum):
    """Enforcement action taken when a DLP rule matches content."""

    allow = "allow"
    warn = "warn"
    redact = "redact"
    block = "block"
    quarantine = "quarantine"


class DlpScanPoint(StrEnum):
    """Pipeline stage where DLP scanning runs."""

    user_prompt = "user_prompt"
    tool_args = "tool_args"
    tool_result = "tool_result"
    file_upload = "file_upload"
    output_export = "output_export"
    memory_write = "memory_write"


class DlpRule(_StrictContract):
    """Single DLP detection rule mapping data category and scan point to action."""

    rule_id: str
    category: str
    scan_point: DlpScanPoint
    action: DlpAction = DlpAction.redact
    severity: Literal["low", "medium", "high", "critical"] = "high"
    enabled: bool = True


class DlpPolicy(_StrictContract):
    """Organization DLP policy configuration with versioned rules."""

    org_id: str
    version: int = 1
    rules: list[DlpRule] = Field(default_factory=list)
    updated_by: str = ""
    default_action: DlpAction = DlpAction.warn


class DlpFinding(_StrictContract):
    """Redacted DLP match metadata; never stores raw sensitive matched values."""

    rule_id: str
    category: str
    scan_point: DlpScanPoint
    action: DlpAction
    severity: Literal["low", "medium", "high", "critical"] = "high"
    value_hash: str = Field(min_length=16, max_length=128)
    redacted_preview: str = Field(default="[REDACTED]", max_length=64)
    start_offset: int = Field(default=0, ge=0)
    end_offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _validate_bounds_and_redaction(self) -> DlpFinding:
        if self.end_offset < self.start_offset:
            raise ValueError("end_offset must be >= start_offset")
        return self


class CustodianAck(_StrictContract):
    """Record of a custodian acknowledging a legal hold notice."""

    custodian_id: str
    acknowledged_at: datetime
    note: str = ""


class LegalHold(_StrictContract):
    """Organization legal hold preventing deletion across covered scopes."""

    hold_id: str
    org_id: str
    reason: str
    created_by: str
    user_ids: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    start_at: datetime | None = None
    end_at: datetime | None = None
    active: bool = True
    released_at: datetime | None = None
    custodians: list[CustodianAck] = Field(default_factory=list)


class ComplianceControl(_StrictContract):
    """SOC 2 / ISO 27001 compliance control catalog definition."""

    id: str
    framework: str
    title: str
    collector_ref: str
    automated: bool = True
    owner_role: str = "security_ops"


class EvidenceRecord(_StrictContract):
    """Tamper-evident signed compliance evidence record."""

    org_id: str
    control_id: str
    result: Literal["pass", "fail", "skip"]
    evidence_key: str
    signed_at: datetime
    sha256_hash: str = Field(min_length=64, max_length=64)
    summary: str = ""


class KeyConfig(_StrictContract):
    """Customer-managed encryption key (BYOK) metadata configuration."""

    org_id: str
    provider: Literal["aws_kms", "gcp_kms", "azure_kv", "vault_transit", "hsm_pkcs11"]
    key_ref: str
    state: Literal["active", "rotating", "pending_revoke", "revoked"] = "active"
    rotated_at: datetime | None = None
    revoked_at: datetime | None = None


class SiemConfig(_StrictContract):
    """SIEM export destination metadata (secret stays in reference store)."""

    id: str
    org_id: str
    siem_type: Literal["splunk_hec", "datadog", "elastic", "sentinel", "s3_syslog"]
    endpoint: str
    secret_ref: str
    redact_fields: list[str] = Field(
        default_factory=lambda: ["prompt", "content", "secret"]
    )
    enabled: bool = True


class SessionPolicy(_StrictContract):
    """Organization session lifetime, idle timeout, and device limits."""

    org_id: str
    max_age_minutes: int = Field(default=480, ge=5)
    idle_timeout_minutes: int = Field(default=60, ge=5)
    max_concurrent_devices: int = Field(default=5, ge=1)
    require_step_up_for_risky: bool = True


class IpAllowlist(_StrictContract):
    """Organization CIDR IP allowlist configuration."""

    org_id: str
    cidrs: list[str] = Field(default_factory=list)
    trust_proxy_headers: bool = False
    recovery_bypass_enabled: bool = True


class ApprovalRequest(_StrictContract):
    """Multi-approver (N-of-M) governance request."""

    request_id: str
    org_id: str
    action: str
    requested_by: str
    required_approvals: int = Field(default=2, ge=1)
    approvers: list[str] = Field(default_factory=list)
    state: Literal["pending", "approved", "rejected", "expired"] = "pending"
    expires_at: datetime | None = None


class BreakGlassGrant(_StrictContract):
    """Time-bounded emergency break-glass access grant with mandatory audit reason."""

    grant_id: str
    org_id: str
    actor_id: str
    reason: str = Field(min_length=5)
    expires_at: datetime
    active: bool = True


__all__ = [
    "ApprovalRequest",
    "BreakGlassGrant",
    "ComplianceControl",
    "CustodianAck",
    "DlpAction",
    "DlpFinding",
    "DlpPolicy",
    "DlpRule",
    "DlpScanPoint",
    "EvidenceRecord",
    "IpAllowlist",
    "KeyConfig",
    "LegalHold",
    "SessionPolicy",
    "SiemConfig",
]

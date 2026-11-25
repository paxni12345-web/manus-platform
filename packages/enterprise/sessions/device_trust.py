"""Device trust posture evaluation for enterprise sessions."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class TrustLevel(StrEnum):
    """Ordered device trust levels from untrusted to managed."""

    untrusted = "untrusted"
    low = "low"
    medium = "medium"
    high = "high"
    managed = "managed"


_TRUST_RANK: dict[TrustLevel, int] = {
    TrustLevel.untrusted: 0,
    TrustLevel.low: 1,
    TrustLevel.medium: 2,
    TrustLevel.high: 3,
    TrustLevel.managed: 4,
}


class DevicePosture(BaseModel):
    """Reported security posture signals for a client device."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    device_id: str
    os_family: str
    is_managed: bool = False
    disk_encrypted: bool = False
    os_up_to_date: bool = False
    edr_active: bool = False
    compromised: bool = False


class DeviceTrustError(PermissionError):
    """Raised when a device fails minimum trust level requirements."""


class DeviceTrustEvaluator:
    """Computes and enforces device trust levels from posture signals."""

    def evaluate(self, posture: DevicePosture) -> TrustLevel:
        """Compute a TrustLevel from device posture signals."""
        if posture.compromised:
            return TrustLevel.untrusted
        if (
            posture.is_managed
            and posture.disk_encrypted
            and posture.os_up_to_date
            and posture.edr_active
        ):
            return TrustLevel.managed
        if posture.disk_encrypted and posture.os_up_to_date:
            return TrustLevel.high
        if posture.disk_encrypted or posture.os_up_to_date:
            return TrustLevel.medium
        return TrustLevel.low

    def meets_minimum(self, posture: DevicePosture, minimum: TrustLevel) -> bool:
        """Return True if evaluated trust level meets or exceeds minimum."""
        level = self.evaluate(posture)
        return _TRUST_RANK[level] >= _TRUST_RANK[minimum]

    def require_trust(self, posture: DevicePosture, minimum: TrustLevel) -> TrustLevel:
        """Enforce minimum device trust level, raising DeviceTrustError on failure."""
        level = self.evaluate(posture)
        if _TRUST_RANK[level] < _TRUST_RANK[minimum]:
            raise DeviceTrustError(
                f"Device {posture.device_id!r} trust {level} < required {minimum}"
            )
        return level

"""Privacy checks: k-anonymity enforcement and active consent auditing."""

from __future__ import annotations

from packages.mlops.privacy.consent_audit import (
    ConsentAuditor,
    ConsentAuditReport,
    TrainingRowConsent,
)
from packages.mlops.privacy.k_anonymity_check import (
    KAnonymityResult,
    enforce_k_anonymity,
)

__all__ = [
    "ConsentAuditReport",
    "ConsentAuditor",
    "KAnonymityResult",
    "TrainingRowConsent",
    "enforce_k_anonymity",
]

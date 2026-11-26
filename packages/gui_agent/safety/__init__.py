"""Safety, allowlist, sensitive-screen takeover, approval, and audit modules."""

from __future__ import annotations

from packages.gui_agent.safety.action_policy import (
    ActionPolicyEvaluator,
    ActionPolicyResult,
    ActionRiskLevel,
)
from packages.gui_agent.safety.app_allowlist import (
    AllowlistDecision,
    AllowlistPolicy,
    AppAllowlist,
)
from packages.gui_agent.safety.audit import GuiAuditEntry, GuiAuditLogger
from packages.gui_agent.safety.confirm_gate import (
    ApprovalPort,
    ConfirmDecision,
    ConfirmGate,
    ConfirmOutcome,
    ConfirmRequest,
)
from packages.gui_agent.safety.recording_policy import RecordingPolicyManager
from packages.gui_agent.safety.sensitive_screen import (
    SensitiveScreenDetector,
    SensitiveScreenMatch,
    TakeoverRequested,
)
from packages.gui_agent.safety.takeover_bridge import (
    TakeoverBridge,
    trigger_to_takeover_reason,
)

__all__ = [
    "ActionPolicyEvaluator",
    "ActionPolicyResult",
    "ActionRiskLevel",
    "AllowlistDecision",
    "AllowlistPolicy",
    "AppAllowlist",
    "ApprovalPort",
    "ConfirmDecision",
    "ConfirmGate",
    "ConfirmOutcome",
    "ConfirmRequest",
    "GuiAuditEntry",
    "GuiAuditLogger",
    "RecordingPolicyManager",
    "SensitiveScreenDetector",
    "SensitiveScreenMatch",
    "TakeoverBridge",
    "TakeoverRequested",
    "trigger_to_takeover_reason",
]

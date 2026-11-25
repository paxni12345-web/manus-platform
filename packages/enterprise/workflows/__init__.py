"""Enterprise approval, break-glass, delegation, and SoD workflows."""

from packages.enterprise.workflows.break_glass import (
    BreakGlassAuditEntry,
    BreakGlassError,
    BreakGlassManager,
)
from packages.enterprise.workflows.custom_roles import (
    CONFLICTING_PERMISSION_PAIRS,
    KNOWN_PERMISSIONS,
    CustomRole,
    CustomRoleRegistry,
    RoleValidationError,
)
from packages.enterprise.workflows.delegated_admin import (
    AdminScope,
    DelegatedAdminManager,
    DelegatedScopeError,
)
from packages.enterprise.workflows.multi_approver import (
    ApprovalError,
    MultiApproverWorkflow,
)
from packages.enterprise.workflows.separation_of_duties import (
    SeparationOfDutiesEnforcer,
    SodRule,
    SodViolationError,
)

__all__ = [
    "AdminScope",
    "ApprovalError",
    "BreakGlassAuditEntry",
    "BreakGlassError",
    "BreakGlassManager",
    "CONFLICTING_PERMISSION_PAIRS",
    "CustomRole",
    "CustomRoleRegistry",
    "DelegatedAdminManager",
    "DelegatedScopeError",
    "KNOWN_PERMISSIONS",
    "MultiApproverWorkflow",
    "RoleValidationError",
    "SeparationOfDutiesEnforcer",
    "SodRule",
    "SodViolationError",
]

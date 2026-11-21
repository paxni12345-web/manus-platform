"""Enable PostgreSQL Row Level Security on all extension tables (no-op on SQLite).

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-21
"""

from __future__ import annotations

from typing import Final

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_CUR_ORG = "current_setting('app.current_org_id', true)"

_OWNER_POLYMORPHIC = (
    _BYPASS
    + " OR (owner_type = 'user' AND owner_id = "
    + _CUR_USER
    + ") OR (owner_type = 'org' AND owner_id = "
    + _CUR_ORG
    + ")"
)
_USER_DIRECT = _BYPASS + " OR user_id = " + _CUR_USER
_ORG_DIRECT = _BYPASS + " OR org_id = " + _CUR_ORG
_TASK_SCOPED = (
    _BYPASS  # noqa: S608
    + " OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id AND (t.user_id = "
    + _CUR_USER
    + " OR (t.org_id IS NOT NULL AND t.org_id = "
    + _CUR_ORG
    + ")))"
)

_TABLE_POLICIES: Final[tuple[tuple[str, str], ...]] = (
    ("connector_accounts", _OWNER_POLYMORPHIC),
    (
        "connector_tokens",
        _BYPASS  # noqa: S608
        + " OR EXISTS (SELECT 1 FROM connector_accounts ca WHERE ca.id = account_id "
        + "AND ((ca.owner_type = 'user' AND ca.owner_id = "
        + _CUR_USER
        + ") OR (ca.owner_type = 'org' AND ca.owner_id = "
        + _CUR_ORG
        + ")))",
    ),
    ("mcp_servers", _OWNER_POLYMORPHIC),
    ("skills", _BYPASS + " OR owner_type = 'system' OR (" + _OWNER_POLYMORPHIC + ")"),
    (
        "memory_items",
        _BYPASS
        + " OR (scope = 'user' AND owner_id = "
        + _CUR_USER
        + ") OR (scope = 'org' AND owner_id = "
        + _CUR_ORG
        + ")",
    ),
    ("documents", _OWNER_POLYMORPHIC),
    (
        "memory_chunks",
        _BYPASS + " OR owner_id = " + _CUR_USER + " OR owner_id = " + _CUR_ORG,
    ),
    ("schedules", _OWNER_POLYMORPHIC),
    (
        "job_runs",
        _BYPASS  # noqa: S608
        + " OR EXISTS (SELECT 1 FROM schedules s WHERE s.id = schedule_id "
        + "AND ((s.owner_type = 'user' AND s.owner_id = "
        + _CUR_USER
        + ") OR (s.owner_type = 'org' AND s.owner_id = "
        + _CUR_ORG
        + ")))",
    ),
    ("triggers", _OWNER_POLYMORPHIC),
    (
        "organizations",
        _BYPASS  # noqa: S608
        + " OR id = "
        + _CUR_ORG
        + " OR EXISTS (SELECT 1 FROM members m WHERE m.org_id = id AND m.user_id = "
        + _CUR_USER
        + ")",
    ),
    ("members", _BYPASS + " OR org_id = " + _CUR_ORG + " OR user_id = " + _CUR_USER),
    ("invitations", _ORG_DIRECT),
    ("org_policies", _ORG_DIRECT),
    ("notifications", _USER_DIRECT),
    ("notification_prefs", _USER_DIRECT),
    ("webhook_endpoints", _OWNER_POLYMORPHIC),
    (
        "webhook_deliveries",
        _BYPASS  # noqa: S608
        + " OR EXISTS (SELECT 1 FROM webhook_endpoints w WHERE w.id = endpoint_id "
        + "AND ((w.owner_type = 'user' AND w.owner_id = "
        + _CUR_USER
        + ") OR (w.owner_type = 'org' AND w.owner_id = "
        + _CUR_ORG
        + ")))",
    ),
    (
        "task_templates",
        _BYPASS
        + " OR visibility IN ('builtin', 'public') OR ("
        + _OWNER_POLYMORPHIC
        + ")",
    ),
    ("feedback", _TASK_SCOPED),
    ("share_links", _TASK_SCOPED),
    ("browser_profiles", _USER_DIRECT),
    ("takeover_sessions", _TASK_SCOPED),
    ("retention_jobs", _OWNER_POLYMORPHIC),
)


def upgrade() -> None:
    """Apply PostgreSQL RLS policies to extension tables; no-op on SQLite."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for table, expr in _TABLE_POLICIES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation_{table} ON {table} USING ({expr})")


def downgrade() -> None:
    """Remove PostgreSQL RLS policies from extension tables; no-op on SQLite."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for table, _ in reversed(_TABLE_POLICIES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

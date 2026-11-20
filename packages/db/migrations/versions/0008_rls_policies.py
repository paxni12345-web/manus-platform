"""Enable PostgreSQL Row Level Security tenant isolation policies (no-op on SQLite).

Revision ID: 0008_rls_policies
Revises: 0007_approvals
Create Date: 2026-11-13
"""

from __future__ import annotations

from typing import Final

from alembic import op

revision = "0008_rls_policies"
down_revision = "0007_approvals"
branch_labels = None
depends_on = None

_PG_UPGRADE_STATEMENTS: Final[tuple[str, ...]] = (
    "ALTER TABLE users ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_users ON users USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR id = current_setting('app.current_user_id', true))",
    "ALTER TABLE tasks ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_tasks ON tasks USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR user_id = current_setting('app.current_user_id', true))",
    "ALTER TABLE usage_ledger ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_usage_ledger ON usage_ledger USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR user_id = current_setting('app.current_user_id', true))",
    "ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_api_keys ON api_keys USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR user_id = current_setting('app.current_user_id', true))",
    "ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_subscriptions ON subscriptions USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR user_id = current_setting('app.current_user_id', true))",
    "ALTER TABLE messages ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_messages ON messages USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
    "ALTER TABLE events ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_events ON events USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
    "ALTER TABLE steps ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_steps ON steps USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
    "ALTER TABLE files ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_files ON files USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
    "ALTER TABLE checkpoints ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_checkpoints ON checkpoints USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
    "ALTER TABLE sandboxes ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_sandboxes ON sandboxes USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR (task_id IS NOT NULL AND EXISTS (SELECT 1 FROM tasks t "
    "WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true))))",
    "ALTER TABLE approvals ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY tenant_isolation_approvals ON approvals USING ("
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true)))",
)

_PG_DOWNGRADE_STATEMENTS: Final[tuple[str, ...]] = (
    "DROP POLICY IF EXISTS tenant_isolation_approvals ON approvals",
    "ALTER TABLE approvals DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_sandboxes ON sandboxes",
    "ALTER TABLE sandboxes DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_checkpoints ON checkpoints",
    "ALTER TABLE checkpoints DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_files ON files",
    "ALTER TABLE files DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_steps ON steps",
    "ALTER TABLE steps DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_events ON events",
    "ALTER TABLE events DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_messages ON messages",
    "ALTER TABLE messages DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_subscriptions ON subscriptions",
    "ALTER TABLE subscriptions DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_api_keys ON api_keys",
    "ALTER TABLE api_keys DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_usage_ledger ON usage_ledger",
    "ALTER TABLE usage_ledger DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_tasks ON tasks",
    "ALTER TABLE tasks DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS tenant_isolation_users ON users",
    "ALTER TABLE users DISABLE ROW LEVEL SECURITY",
)


def upgrade() -> None:
    """Apply PostgreSQL RLS policies; cleanly no-op on SQLite."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for stmt in _PG_UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    """Remove PostgreSQL RLS policies; cleanly no-op on SQLite."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for stmt in _PG_DOWNGRADE_STATEMENTS:
        op.execute(stmt)

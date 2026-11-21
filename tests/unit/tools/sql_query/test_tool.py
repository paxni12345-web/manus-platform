"""Unit tests for packages/tools/sql_query/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.sql_query import SqlQueryArgs, SqlQueryTool


@pytest.mark.asyncio
async def test_sql_query_executes_select_and_blocks_writes_and_attach(
    tmp_path: Path,
) -> None:
    (tmp_path / "orders.csv").write_text(
        "id,total\n1,100\n2,250\n3,50\n", encoding="utf-8"
    )
    tool = SqlQueryTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)

    res = await tool.run(
        SqlQueryArgs(
            query="SELECT COUNT(*) AS cnt, SUM(total) AS grand_total FROM orders",
            files=["orders.csv"],
        ),
        ctx,
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["rows"] == [[3, 400]]

    for bad_sql in (
        "DROP TABLE orders",
        "INSERT INTO orders VALUES (4, 999)",
        "ATTACH DATABASE '/etc/passwd' AS ext",
    ):
        blocked = await tool.run(SqlQueryArgs(query=bad_sql, files=["orders.csv"]), ctx)
        assert blocked.ok is False
        assert blocked.error is not None
        assert blocked.error.code == ErrorCode.TOOL_POLICY_DENIED

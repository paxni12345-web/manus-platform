"""Unit tests for packages/tools/data_profile/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.data_profile import DataProfileArgs, DataProfileTool


@pytest.mark.asyncio
async def test_data_profile_handles_csv_and_xlsx(tmp_path: Path) -> None:
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("item,amount\nA,10\nA,10\nB,\n", encoding="utf-8")

    xlsx_path = tmp_path / "sales.xlsx"
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["item", "price"])
    ws.append(["X", 100])
    ws.append(["Y", 200])
    wb.save(xlsx_path)

    tool = DataProfileTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)

    res_csv = await tool.run(DataProfileArgs(path="sales.csv", sample_rows=2), ctx)
    assert res_csv.ok is True
    assert isinstance(res_csv.output, dict)
    assert res_csv.output["row_count"] == 3
    assert res_csv.output["duplicate_rows"] == 1
    amount_col = res_csv.output["columns"][1]
    assert amount_col["null_count"] == 1
    assert len(res_csv.output["sample"]) == 2

    res_xlsx = await tool.run(DataProfileArgs(path="sales.xlsx"), ctx)
    assert res_xlsx.ok is True
    assert isinstance(res_xlsx.output, dict)
    assert res_xlsx.output["row_count"] == 2

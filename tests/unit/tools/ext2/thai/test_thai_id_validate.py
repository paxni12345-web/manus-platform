"""Unit tests for packages.tools.ext2.thai.thai_id_validate."""

from __future__ import annotations

import logging

import pytest

from packages.tools.base import ToolContext
from packages.tools.ext2.thai.thai_id_validate import (
    ThaiIdValidateArgs,
    ThaiIdValidateTool,
)


async def test_thai_id_validate_never_logs_raw_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    raw_id = "1101700203457"
    # Ensure check digit is valid
    total = sum(int(raw_id[i]) * (13 - i) for i in range(12))
    valid_id = f"{raw_id[:12]}{(11 - (total % 11)) % 10}"

    tool = ThaiIdValidateTool()
    ctx = ToolContext(task_id="t1")
    with caplog.at_level(logging.DEBUG):
        res = await tool.run(
            ThaiIdValidateArgs(id_number=valid_id, kind="national_id"), ctx
        )

    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["valid"] is True
    assert valid_id not in caplog.text
    assert valid_id[:12] not in caplog.text

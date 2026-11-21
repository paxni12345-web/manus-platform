"""Unit tests for packages/docgen/xlsx/validator.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.docgen.xlsx.validator import validate_xlsx_file


def test_validator_detects_broken_formula_errors_after_recalc(tmp_path: Path) -> None:
    broken = tmp_path / "broken.xlsx"
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws["A1"] = "#REF!"
    ws["B2"] = "#DIV/0!"
    wb.save(broken)

    def fake_lo(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    res = validate_xlsx_file(broken, runner=fake_lo)
    assert res.ok is False
    assert res.recalculated is True
    tokens = {f.value for f in res.findings}
    assert tokens == {"#REF!", "#DIV/0!"}

"""Unit tests for scripts/gen_ts_types.py TS schema emission and parity checks.

Target: scripts/gen_ts_types.py.
Constraints: Verifies added Pydantic fields propagate to TS output and `--check` parity.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Literal

import pytest
from pydantic import BaseModel

from scripts.gen_ts_types import (
    check_ts_parity,
    main,
    model_to_ts_interface,
    render_ts_bundle,
)

pytestmark = pytest.mark.unit


class _SampleLocale(StrEnum):
    TH = "th"
    EN = "en"


def test_adding_field_to_pydantic_model_updates_generated_ts() -> None:
    """Adding a field to a Pydantic model updates the rendered TypeScript interface."""

    class SampleDto(BaseModel):
        id: str
        count: int

    initial_ts = render_ts_bundle([SampleDto], [_SampleLocale])
    assert "id: string;" in initial_ts
    assert "count: number;" in initial_ts
    assert 'export type _SampleLocale =\n  | "th"\n  | "en";' in initial_ts
    assert "priority" not in initial_ts

    class SampleDtoV2(BaseModel):
        id: str
        count: int
        tags: list[str]
        locale: _SampleLocale = _SampleLocale.TH
        priority: int | None = None

    SampleDtoV2.__name__ = "SampleDto"
    updated_ts = render_ts_bundle([SampleDtoV2], [_SampleLocale])
    assert updated_ts != initial_ts
    assert "tags: string[];" in updated_ts
    assert "locale?: _SampleLocale;" in updated_ts
    assert "priority?: number | null;" in updated_ts


def test_model_to_ts_interface_handles_literals_and_dicts() -> None:
    """model_to_ts_interface renders Literal unions and Record<string, V> dicts."""

    class ConfigSnippet(BaseModel):
        mode: Literal["fast", "deep"]
        weights: dict[str, float]
        flag: bool = True

    ts = model_to_ts_interface(ConfigSnippet)
    assert 'mode: "fast" | "deep";' in ts
    assert "weights: Record<string, number>;" in ts
    assert "flag?: boolean;" in ts


def test_check_ts_parity_passes_on_repository_contracts() -> None:
    """Repository packages/contracts matches packages/contracts-ts/src via --check."""
    repo_root = Path(__file__).resolve().parents[3]
    ts_dir = repo_root / "packages" / "contracts-ts" / "src"
    assert check_ts_parity(ts_dir) == []
    assert main(["--root", str(repo_root), "--check"]) == 0


def test_check_ts_parity_detects_missing_field_and_cli_out(tmp_path: Path) -> None:
    """Parity checker detects drift in temp TS files and --out writes valid TS."""
    bad_ts_dir = tmp_path / "contracts-ts" / "src"
    bad_ts_dir.mkdir(parents=True)
    (bad_ts_dir / "task.ts").write_text(
        'export const CONTRACT_VERSION = "0.0.1";\n'
        "export interface Task {\n  id: string;\n}\n",
        encoding="utf-8",
    )
    errors = check_ts_parity(bad_ts_dir)
    assert any("CONTRACT_VERSION mismatch" in err for err in errors)
    assert any("missing TS fields" in err for err in errors)

    out_file = tmp_path / "generated" / "contracts.ts"
    assert main(["--out", str(out_file)]) == 0
    generated = out_file.read_text(encoding="utf-8")
    assert "export interface Task {" in generated
    assert "export interface CreateTaskRequest {" in generated

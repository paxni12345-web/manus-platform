"""Unit tests for CheckerRegistry, CheckerMeta, and CheckerProtocol."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import (
    CheckerMeta,
    CheckerProtocol,
    CheckerRegistry,
)
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


class _DummyChecker:
    def __init__(self, meta: CheckerMeta) -> None:
        self._meta = meta

    @property
    def meta(self) -> CheckerMeta:
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason="ok",
        )


def test_register_and_duplicate_raises_value_error() -> None:
    registry = CheckerRegistry()
    c1 = _DummyChecker(CheckerMeta(id="syntax", risk=CheckerRisk.low))
    assert isinstance(c1, CheckerProtocol)
    registry.register(c1)
    assert registry.has("syntax")
    assert registry.get("syntax").meta.id == "syntax"

    with pytest.raises(ValueError, match="Duplicate checker id"):
        registry.register(_DummyChecker(CheckerMeta(id="syntax")))


def test_ordered_for_execution_sorts_by_risk_then_cost() -> None:
    registry = CheckerRegistry()
    registry.register(
        _DummyChecker(
            CheckerMeta(
                id="judge",
                risk=CheckerRisk.high,
                est_cost_usd=Decimal("0.05"),
                timeout_s=30.0,
            )
        )
    )
    registry.register(
        _DummyChecker(
            CheckerMeta(
                id="pytest",
                risk=CheckerRisk.medium,
                est_cost_usd=Decimal("0.001"),
            )
        )
    )
    registry.register(
        _DummyChecker(
            CheckerMeta(
                id="file_exists",
                risk=CheckerRisk.low,
                est_cost_usd=Decimal("0"),
            )
        )
    )

    ordered = registry.ordered_for_execution(["judge", "pytest", "file_exists"])
    assert [c.meta.id for c in ordered] == ["file_exists", "pytest", "judge"]
    assert [m.id for m in registry.list_metas(risk=CheckerRisk.medium)] == ["pytest"]


def test_get_missing_raises_key_error() -> None:
    registry = CheckerRegistry()
    assert registry.get_optional("missing") is None
    with pytest.raises(KeyError):
        registry.get("missing")

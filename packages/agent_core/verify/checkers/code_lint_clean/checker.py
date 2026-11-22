"""Checker code_lint_clean: verify Python syntax/AST and recorded lint output are clean.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_LINT_KINDS = frozenset({"lint_result", "ruff_result", "mypy_result", "command_output"})
_ERROR_LINE_RE = re.compile(r"^(.+?):(\d+):(?:\d+:)?\s*(.+)$", re.MULTILINE)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _check_ast_file(path: Path, raw_path: str) -> tuple[str, str] | None:
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=raw_path)
    except SyntaxError as exc:
        line = exc.lineno or 1
        return f"{raw_path}:{line}", f"SyntaxError at {raw_path}:{line}: {exc.msg}"
    except UnicodeDecodeError as exc:
        return raw_path, f"Encoding error in {raw_path}: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            return (
                f"{raw_path}:{node.lineno}",
                f"Bare 'except:' clause at {raw_path}:{node.lineno}.",
            )
    return None


class CodeLintCleanChecker:
    """Verify Python files parse cleanly without severe lint issues or reported
    errors."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="code_lint_clean",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify code has no syntax errors, bare excepts, or severe lint errors."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Inspect Python source files and/or recorded lint output."""
        raw_errors = criterion.params.get("lint_errors")
        if isinstance(raw_errors, list) and raw_errors:
            first = str(raw_errors[0])
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Lint error(s) reported: {first}",
                location=first.split(" ", 1)[0],
                confidence=1.0,
            )

        for ev in evidence:
            if ev.kind in _LINT_KINDS and ev.snippet.strip():
                m = _ERROR_LINE_RE.search(ev.snippet)
                if m and (
                    "error" in ev.snippet.lower() or "found" in ev.snippet.lower()
                ):
                    loc = f"{m.group(1)}:{m.group(2)}"
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Lint/typecheck error at {loc}: {m.group(3)}",
                        location=loc,
                        evidence_refs=[ev],
                        confidence=1.0,
                    )

        py_targets: list[str] = []
        single = criterion.params.get("path")
        if isinstance(single, str) and single.strip():
            py_targets.append(single.strip())
        many = criterion.params.get("paths")
        if isinstance(many, list):
            py_targets.extend(str(p).strip() for p in many if str(p).strip())
        if not py_targets:
            for ev in evidence:
                if ev.path.strip().lower().endswith(".py"):
                    py_targets.append(ev.path.strip())

        if not py_targets and not any(ev.kind in _LINT_KINDS for ev in evidence):
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No Python files or lint output evidence provided.",
                confidence=0.0,
            )

        for raw_path in py_targets:
            resolved = _resolve_path(raw_path, workspace_root)
            if not resolved.is_file():
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Source file not found: {raw_path}",
                    location=raw_path,
                    confidence=1.0,
                )
            err = _check_ast_file(resolved, raw_path)
            if err is not None:
                loc, msg = err
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=msg,
                    location=loc,
                    confidence=1.0,
                )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Lint check clean ({len(py_targets)} file(s) checked).",
            confidence=1.0,
        )


__all__ = ["CodeLintCleanChecker"]

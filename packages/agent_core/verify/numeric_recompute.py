"""Independent Decimal recomputation and safe AST spreadsheet formula evaluator.

Callers: Numeric deterministic checker, verification pipeline.
Constraints: Uses Decimal + ast ONLY (NEVER eval()); zero agent_core or DB imports.
"""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict

from packages.contracts.verify import CheckOutcome, CheckResult

NumberInput = Decimal | int | str

_RANGE_REF_RE = re.compile(
    r"\b([A-Za-z]{1,3})([1-9][0-9]{0,4}):([A-Za-z]{1,3})([1-9][0-9]{0,4})\b"
)

_BIN_OPS: dict[type[ast.operator], Callable[[Decimal, Decimal], Decimal]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[Decimal], Decimal]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


class NumericCheck(BaseModel):
    """Result of a single independent numeric or formula recomputation."""

    model_config = ConfigDict(frozen=True)

    label: str
    passed: bool
    expected: Decimal
    actual: Decimal | None = None
    reason: str


def to_decimal(value: NumberInput | float) -> Decimal:
    """Convert numeric input to Decimal safely via string representation."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise ValueError("Boolean cannot be converted to Decimal")
    try:
        cleaned = str(value).strip().replace(",", "")
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value: {value!r}") from exc


def _expand_range(
    c1: str,
    r1: int,
    c2: str,
    r2: int,
    cells: Mapping[str, NumberInput | float],
) -> list[Decimal]:
    def col_idx(col: str) -> int:
        return sum(
            (ord(ch) - ord("A") + 1) * (26**i)
            for i, ch in enumerate(reversed(col.upper()))
        )

    def idx_col(idx: int) -> str:
        chars: list[str] = []
        while idx > 0:
            idx, rem = divmod(idx - 1, 26)
            chars.append(chr(ord("A") + rem))
        return "".join(reversed(chars))

    c_start, c_end = sorted((col_idx(c1), col_idx(c2)))
    r_start, r_end = sorted((r1, r2))
    return [
        to_decimal(cells[f"{idx_col(ci)}{ri}"])
        for ci in range(c_start, c_end + 1)
        for ri in range(r_start, r_end + 1)
        if f"{idx_col(ci)}{ri}" in cells
    ]


def _eval_func(
    name: str, args: Sequence[ast.expr], cells: Mapping[str, NumberInput | float]
) -> Decimal:
    vals = [
        _eval_ast_node(elt, cells)
        for arg in args
        for elt in (arg.elts if isinstance(arg, ast.List | ast.Tuple) else [arg])
    ]
    if name == "SUM":
        return sum(vals, start=Decimal(0))
    if name == "COUNT":
        return Decimal(len(vals))
    if not vals:
        raise ValueError(f"{name} requires at least one value")
    if name == "AVERAGE":
        return sum(vals, start=Decimal(0)) / Decimal(len(vals))
    if name == "MIN":
        return min(vals)
    if name == "MAX":
        return max(vals)
    raise ValueError(f"Unsupported formula function: {name}")


def _eval_ast_node(
    node: ast.AST,
    cells: Mapping[str, NumberInput | float],
) -> Decimal:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, cells)
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        if isinstance(node.value, bool):
            raise ValueError("Boolean literal not allowed in formula")
        return to_decimal(node.value)
    if isinstance(node, ast.Name):
        key = node.id.upper()
        if key in cells:
            return to_decimal(cells[key])
        raise ValueError(f"Unknown cell reference: {node.id}")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_ast_node(node.operand, cells))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_ast_node(node.left, cells)
        right = _eval_ast_node(node.right, cells)
        if isinstance(node.op, ast.Div) and right == Decimal(0):
            raise ZeroDivisionError("Division by zero in formula")
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.keywords:
            raise ValueError("Keyword arguments are not allowed in formulas")
        return _eval_func(node.func.id.upper(), node.args, cells)
    raise ValueError(f"Disallowed AST node in formula: {type(node).__name__}")


def evaluate_formula(
    formula: str,
    cells: Mapping[str, NumberInput | float] | None = None,
) -> Decimal:
    """Safely evaluate a spreadsheet formula (=SUM, =AVERAGE, arithmetic) via ast."""
    expr = formula.strip()
    if expr.startswith("="):
        expr = expr[1:].strip()
    if not expr:
        raise ValueError("Empty formula")

    normalized_cells = {k.upper(): v for k, v in (cells or {}).items()}

    def _replace_range(match: re.Match[str]) -> str:
        c1, r1, c2, r2 = match.groups()
        expanded = _expand_range(c1, int(r1), c2, int(r2), normalized_cells)
        return "[" + ", ".join(str(v) for v in expanded) + "]"

    expr_expanded = _RANGE_REF_RE.sub(_replace_range, expr)
    tree = ast.parse(expr_expanded, mode="eval")
    return _eval_ast_node(tree, normalized_cells)


def _compare_check(
    label: str, actual: Decimal, expected: Decimal, tol: Decimal, unit: str = ""
) -> NumericCheck:
    passed = abs(actual - expected) <= tol
    verb = "matches expected" if passed else "mismatch:"
    reason = f"{label}: {actual}{unit} {verb} {expected}{unit}"
    return NumericCheck(
        label=label, passed=passed, expected=expected, actual=actual, reason=reason
    )


def _zero_div_fail(label: str, expected: Decimal, denom_name: str) -> NumericCheck:
    return NumericCheck(
        label=label,
        passed=False,
        expected=expected,
        actual=None,
        reason=f"{label}: division by zero ({denom_name}=0)",
    )


def verify_sum(
    values: Sequence[NumberInput | float],
    expected: NumberInput | float,
    *,
    tolerance: Decimal = Decimal("0.01"),
    label: str = "sum",
) -> NumericCheck:
    """Independently verify that sum(values) matches expected within tolerance."""
    actual = sum((to_decimal(v) for v in values), start=Decimal(0))
    return _compare_check(label, actual, to_decimal(expected), tolerance)


def verify_percentage(
    part: NumberInput | float,
    total: NumberInput | float,
    expected_pct: NumberInput | float,
    *,
    tolerance: Decimal = Decimal("0.01"),
    label: str = "percentage",
) -> NumericCheck:
    """Independently verify (part / total) * 100 matches expected_pct."""
    exp_dec, total_dec = to_decimal(expected_pct), to_decimal(total)
    if total_dec == Decimal(0):
        return _zero_div_fail(label, exp_dec, "total")
    actual = (to_decimal(part) / total_dec) * Decimal(100)
    return _compare_check(label, actual, exp_dec, tolerance, "%")


def verify_ratio(
    numerator: NumberInput | float,
    denominator: NumberInput | float,
    expected_ratio: NumberInput | float,
    *,
    tolerance: Decimal = Decimal("0.01"),
    label: str = "ratio",
) -> NumericCheck:
    """Independently verify numerator / denominator matches expected_ratio."""
    exp_dec, den_dec = to_decimal(expected_ratio), to_decimal(denominator)
    if den_dec == Decimal(0):
        return _zero_div_fail(label, exp_dec, "denominator")
    return _compare_check(label, to_decimal(numerator) / den_dec, exp_dec, tolerance)


def verify_formula(
    formula: str,
    expected: NumberInput | float,
    *,
    cells: Mapping[str, NumberInput | float] | None = None,
    tolerance: Decimal = Decimal("0.01"),
    label: str = "formula",
) -> NumericCheck:
    """Safely evaluate formula and compare against expected within tolerance."""
    exp_dec = to_decimal(expected)
    try:
        actual = evaluate_formula(formula, cells=cells)
    except (ValueError, ZeroDivisionError, SyntaxError) as exc:
        return NumericCheck(
            label=label,
            passed=False,
            expected=exp_dec,
            actual=None,
            reason=f"{label}: formula error ({exc})",
        )
    return _compare_check(label, actual, exp_dec, tolerance)


def recompute_checks_to_result(
    checks: Sequence[NumericCheck],
    *,
    criterion_id: str = "numeric_recompute",
) -> CheckResult:
    """Aggregate NumericCheck items into a CheckResult."""
    if not checks:
        return CheckResult(
            criterion_id=criterion_id,
            checker="numeric_recompute",
            outcome=CheckOutcome.pass_,
            reason="No numeric checks provided.",
        )
    failed = [c for c in checks if not c.passed]
    outcome = CheckOutcome.fail if failed else CheckOutcome.pass_
    reason = (
        f"{len(failed)}/{len(checks)} numeric check(s) failed: "
        + "; ".join(c.reason for c in failed[:3])
        if failed
        else f"All {len(checks)} numeric recomputation check(s) passed."
    )
    return CheckResult(
        criterion_id=criterion_id,
        checker="numeric_recompute",
        outcome=outcome,
        reason=reason,
    )


__all__ = [
    "NumericCheck",
    "evaluate_formula",
    "recompute_checks_to_result",
    "to_decimal",
    "verify_formula",
    "verify_percentage",
    "verify_ratio",
    "verify_sum",
]

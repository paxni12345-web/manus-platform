"""AST definitions and round-trip serializer for the E37 policy DSL."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import PolicyAction

ScalarValue = str | int | float | bool


class CallExpr(BaseModel):
    """Standard-library predicate call expression."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["call"] = "call"
    name: str
    args: tuple[ScalarValue, ...] = ()


class BoolExpr(BaseModel):
    """Constant boolean expression."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["bool"] = "bool"
    value: bool


class NotExpr(BaseModel):
    """Logical negation expression."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["not"] = "not"
    operand: Expr


class AndExpr(BaseModel):
    """Logical conjunction expression."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["and"] = "and"
    left: Expr
    right: Expr


class OrExpr(BaseModel):
    """Logical disjunction expression."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["or"] = "or"
    left: Expr
    right: Expr


Expr = CallExpr | BoolExpr | NotExpr | AndExpr | OrExpr
NotExpr.model_rebuild()
AndExpr.model_rebuild()
OrExpr.model_rebuild()


class PolicyRule(BaseModel):
    """Single policy rule binding a tool pattern and condition to an action."""

    model_config = ConfigDict(frozen=True)

    id: str
    action: PolicyAction
    tool_pattern: str
    condition: Expr | None = None
    reason: str = ""
    line: int = 1


class PolicyProgram(BaseModel):
    """Compiled policy program containing ordered rules and a default action."""

    model_config = ConfigDict(frozen=True)

    rules: tuple[PolicyRule, ...] = ()
    default_action: PolicyAction = PolicyAction.ask


def _format_scalar(val: ScalarValue) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, str):
        escaped = val.replace('"', '\\"')
        return f'"{escaped}"'
    return str(val)


def expr_to_source(expr: Expr) -> str:
    """Serialize an Expr AST node back to canonical DSL syntax."""
    if isinstance(expr, BoolExpr):
        return "true" if expr.value else "false"
    if isinstance(expr, CallExpr):
        args = ", ".join(_format_scalar(a) for a in expr.args)
        return f"{expr.name}({args})"
    if isinstance(expr, NotExpr):
        inner = expr_to_source(expr.operand)
        if isinstance(expr.operand, (AndExpr, OrExpr)):
            return f"not ({inner})"
        return f"not {inner}"
    if isinstance(expr, AndExpr):
        return f"({expr_to_source(expr.left)} and {expr_to_source(expr.right)})"
    return f"({expr_to_source(expr.left)} or {expr_to_source(expr.right)})"


def program_to_source(program: PolicyProgram) -> str:
    """Serialize a PolicyProgram AST back into readable DSL source text."""
    lines: list[str] = [f"default {program.default_action.value}"]
    for rule in program.rules:
        parts = [f"rule {rule.id}:", rule.action.value, "tool", rule.tool_pattern]
        if rule.condition is not None:
            parts.extend(["when", expr_to_source(rule.condition)])
        if rule.reason:
            escaped_reason = rule.reason.replace('"', '\\"')
            parts.extend(["reason", f'"{escaped_reason}"'])
        lines.append(" ".join(parts))
    return "\n".join(lines)

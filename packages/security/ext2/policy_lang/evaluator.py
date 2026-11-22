"""Deterministic, side-effect-free evaluator for compiled PolicyPrograms."""

from __future__ import annotations

from fnmatch import fnmatchcase

from packages.contracts.security_ext2 import PolicyDecision
from packages.security.ext2.policy_lang.ast import (
    AndExpr,
    BoolExpr,
    Expr,
    NotExpr,
    OrExpr,
    PolicyProgram,
)
from packages.security.ext2.policy_lang.stdlib import STDLIB_FUNCTIONS, EvalContext


def eval_expr(expr: Expr, ctx: EvalContext) -> bool:
    """Evaluate an AST condition expression deterministically against EvalContext."""
    if isinstance(expr, BoolExpr):
        return expr.value
    if isinstance(expr, NotExpr):
        return not eval_expr(expr.operand, ctx)
    if isinstance(expr, AndExpr):
        return eval_expr(expr.left, ctx) and eval_expr(expr.right, ctx)
    if isinstance(expr, OrExpr):
        return eval_expr(expr.left, ctx) or eval_expr(expr.right, ctx)
    fn = STDLIB_FUNCTIONS.get(expr.name)
    if fn is None:
        return False
    return bool(fn(ctx, *expr.args))


def evaluate_policy(program: PolicyProgram, ctx: EvalContext) -> PolicyDecision:
    """Evaluate rules in order against ctx and return a deterministic PolicyDecision."""
    tool_lower = ctx.tool.strip().lower()
    for rule in program.rules:
        if not fnmatchcase(tool_lower, rule.tool_pattern.lower()):
            continue
        if rule.condition is not None and not eval_expr(rule.condition, ctx):
            continue
        reason = rule.reason or (
            f"Matched rule '{rule.id}' ({rule.action.value} tool {rule.tool_pattern})."
        )
        return PolicyDecision(
            action=rule.action,
            matched_rules=[rule.id],
            reason=reason,
            explanation_user=reason,
            taint_sources=list(ctx.taint_sources),
        )

    default_reason = (
        f"No rule matched '{ctx.tool}'; applied default "
        f"action '{program.default_action.value}'."
    )
    return PolicyDecision(
        action=program.default_action,
        matched_rules=[],
        reason=default_reason,
        explanation_user=default_reason,
        taint_sources=list(ctx.taint_sources),
    )

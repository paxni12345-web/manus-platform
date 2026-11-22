"""Readable security policy DSL package for E37."""

from __future__ import annotations

from packages.security.ext2.policy_lang.ast import (
    AndExpr,
    BoolExpr,
    CallExpr,
    Expr,
    NotExpr,
    OrExpr,
    PolicyProgram,
    PolicyRule,
    program_to_source,
)
from packages.security.ext2.policy_lang.evaluator import evaluate_policy
from packages.security.ext2.policy_lang.linter import LintFinding, lint_policy
from packages.security.ext2.policy_lang.parser import PolicySyntaxError, parse_policy
from packages.security.ext2.policy_lang.simulator import (
    SimulationReport,
    simulate_policy,
)
from packages.security.ext2.policy_lang.stdlib import STDLIB_FUNCTIONS, EvalContext
from packages.security.ext2.policy_lang.templates import POLICY_TEMPLATES, get_template
from packages.security.ext2.policy_lang.versioning import (
    PolicyAuditEntry,
    PolicyVersionStore,
)

__all__ = [
    "AndExpr",
    "BoolExpr",
    "CallExpr",
    "EvalContext",
    "Expr",
    "LintFinding",
    "NotExpr",
    "OrExpr",
    "POLICY_TEMPLATES",
    "PolicyAuditEntry",
    "PolicyProgram",
    "PolicyRule",
    "PolicySyntaxError",
    "PolicyVersionStore",
    "STDLIB_FUNCTIONS",
    "SimulationReport",
    "evaluate_policy",
    "get_template",
    "lint_policy",
    "parse_policy",
    "program_to_source",
    "simulate_policy",
]

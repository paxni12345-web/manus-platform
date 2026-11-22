"""Unit tests for deterministic, side-effect-free policy evaluator."""

from __future__ import annotations

from packages.contracts.security_ext2 import PolicyAction, TaintSource
from packages.security.ext2.policy_lang.evaluator import evaluate_policy
from packages.security.ext2.policy_lang.parser import parse_policy
from packages.security.ext2.policy_lang.stdlib import EvalContext


def test_evaluator_is_deterministic_and_pure() -> None:
    prog = parse_policy(
        "\n".join(
            [
                "default ask",
                (
                    "rule r1: deny tool create_payment "
                    'when amount_over(1000) and tainted() reason "Blocked"'
                ),
                'rule r2: allow tool create_payment when role_is("finance")',
            ]
        )
    )
    ctx = EvalContext(
        tool="create_payment",
        role="finance",
        amount=1500.0,
        taint_sources=(TaintSource.untrusted_web,),
    )
    d1 = evaluate_policy(prog, ctx)
    d2 = evaluate_policy(prog, ctx)
    assert d1 == d2
    assert d1.action == PolicyAction.deny
    assert d1.matched_rules == ["r1"]

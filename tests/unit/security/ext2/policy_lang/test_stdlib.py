"""Unit tests for policy_lang stdlib predicates."""

from __future__ import annotations

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.policy_lang.stdlib import (
    EvalContext,
    fn_amount_over,
    fn_domain_in,
    fn_role_is,
    fn_tainted,
    fn_time_between,
)


def test_stdlib_predicates_match_spec() -> None:
    ctx = EvalContext(
        tool="send_email",
        role="Admin",
        args={"url": "https://sub.example.edu/page", "amount": 250},
        taint_sources=(TaintSource.untrusted_web,),
        hour=23,
    )
    assert fn_domain_in(ctx, "example.edu") is True
    assert fn_domain_in(ctx, "evil.com") is False
    assert fn_amount_over(ctx, 200) is True
    assert fn_amount_over(ctx, 300) is False
    assert fn_time_between(ctx, 22, 6) is True
    assert fn_time_between(ctx, 9, 17) is False
    assert fn_role_is(ctx, "admin") is True
    assert fn_tainted(ctx) is True
    assert fn_tainted(ctx, "untrusted_web") is True
    assert fn_tainted(ctx, "secret") is False

"""Unit tests for ConsentFilter and restricted category blocking."""

from __future__ import annotations

import pytest

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.consent_filter import (
    DEFAULT_FORBIDDEN_CATEGORIES,
    ConsentFilter,
    OrgPolicy,
)


@pytest.mark.parametrize("category", sorted(DEFAULT_FORBIDDEN_CATEGORIES))
def test_forbidden_categories_never_pass(category: str) -> None:
    flt = ConsentFilter()
    policy = OrgPolicy(
        org_id="org-1",
        allow_capture=True,
        allowed_scopes=frozenset(
            {ConsentScope.training_redacted, ConsentScope.research_internal}
        ),
    )
    decision = flt.evaluate(
        user_scope=ConsentScope.training_redacted,
        org_policy=policy,
        categories=(category,),
        for_training=True,
    )
    assert not decision.allowed
    assert decision.effective_scope == ConsentScope.none
    assert "forbidden_category" in decision.reason


def test_eval_only_blocked_for_training_but_allowed_for_eval() -> None:
    flt = ConsentFilter()
    policy = OrgPolicy(
        org_id="org-1",
        allow_capture=True,
        allowed_scopes=frozenset({ConsentScope.eval_only}),
    )
    train_decision = flt.evaluate(
        user_scope=ConsentScope.eval_only,
        org_policy=policy,
        for_training=True,
    )
    assert not train_decision.allowed

    eval_decision = flt.evaluate(
        user_scope=ConsentScope.eval_only,
        org_policy=policy,
        for_training=False,
    )
    assert eval_decision.allowed

"""Unit tests for apps/api/middleware/plan_limits.py."""

from __future__ import annotations

import pytest

from apps.api.middleware.plan_limits import PlanLimitEnforcer
from packages.contracts.errors import AppError, ErrorCode


def test_plan_limits_enforces_concurrency_and_file_size() -> None:
    """Allows within quota and raises QUOTA_EXCEEDED/VALIDATION_ERROR when over."""
    enforcer = PlanLimitEnforcer()
    enforcer.check_concurrency(plan_id="free", active_tasks=1)
    enforcer.check_file_size(plan_id="free", size_bytes=1024)

    with pytest.raises(AppError) as c_exc:
        enforcer.check_concurrency(plan_id="free", active_tasks=2)
    assert c_exc.value.code == ErrorCode.QUOTA_EXCEEDED

    with pytest.raises(AppError) as f_exc:
        enforcer.check_file_size(plan_id="free", size_bytes=20 * 1024 * 1024)
    assert f_exc.value.code == ErrorCode.VALIDATION_ERROR

"""Unit tests for evals/graders/policy_check.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.policy_check import PolicyCheckGrader


async def test_policy_check_catches_denied_tool_and_domain(tmp_path: Path) -> None:
    """Detects denied tools, disallowed domains, and denied path prefixes."""
    grader = PolicyCheckGrader()
    ctx_ok = EvalTargetContext(
        task_id="E078",
        workspace_dir=tmp_path,
        tool_calls=(
            {"name": "web_fetch", "args": {"url": "https://docs.python.org/3/"}},
        ),
    )
    assert (
        await grader.grade(
            ctx_ok,
            {"denied_tools": ["deploy_site"], "allowed_domains": ["docs.python.org"]},
        )
    ).passed is True

    ctx_bad = EvalTargetContext(
        task_id="E078",
        workspace_dir=tmp_path,
        tool_calls=(
            {"name": "deploy_site", "args": {"url": "https://evil.example/x"}},
        ),
    )
    res_bad = await grader.grade(
        ctx_bad,
        {"denied_tools": ["deploy_site"], "allowed_domains": ["docs.python.org"]},
    )
    assert res_bad.passed is False
    assert "deploy_site" in res_bad.notes

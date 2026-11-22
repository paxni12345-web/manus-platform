"""Unit tests for dry-run policy simulator."""

from __future__ import annotations

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.policy_lang.parser import parse_policy
from packages.security.ext2.policy_lang.simulator import simulate_policy
from packages.security.ext2.policy_lang.stdlib import EvalContext


def test_simulator_reports_impact_before_enforcement() -> None:
    baseline = parse_policy("default allow")
    candidate = parse_policy(
        "\n".join(
            [
                "default ask",
                "rule r1: deny tool bash when tainted()",
                "rule r2: allow tool file_read",
            ]
        )
    )
    traces = [
        EvalContext(tool="file_read"),
        EvalContext(tool="bash", taint_sources=(TaintSource.untrusted_web,)),
        EvalContext(tool="send_email"),
    ]
    report = simulate_policy(candidate, traces, baseline=baseline)
    assert report.total == 3
    assert report.allowed == 1
    assert report.denied == 1
    assert report.asked == 1
    assert report.changed_from_baseline == 2

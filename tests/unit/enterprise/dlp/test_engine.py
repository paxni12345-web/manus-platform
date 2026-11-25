"""Unit tests for DlpEngine including 10KB latency budget."""

from __future__ import annotations

import time

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.engine import DlpEngine


def test_engine_latency_under_50ms_for_10kb() -> None:
    engine = DlpEngine()
    policy = DlpPolicy(
        org_id="org_1",
        rules=[
            DlpRule(
                rule_id="r_email",
                category="pii_email",
                scan_point=DlpScanPoint.user_prompt,
                action=DlpAction.redact,
            )
        ],
    )
    chunk = "Normal business text with email alice@example.com and no secrets. "
    payload = (chunk * 160)[:10240]

    timings_ms: list[float] = []
    for _ in range(10):
        t0 = time.perf_counter()
        result = engine.scan(payload, policy, DlpScanPoint.user_prompt)
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
        assert len(result.findings) > 0
        assert "alice@example.com" not in result.outcome.sanitized_text

    timings_ms.sort()
    p95 = timings_ms[int(0.95 * (len(timings_ms) - 1))]
    assert p95 < 50.0, f"p95 latency too high: {p95:.2f}ms"

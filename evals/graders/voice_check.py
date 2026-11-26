"""Grader verifying voice/telephony latency, AI disclosure, and recording consent.

Callers: evals/runner.py and voice eval tasks.
Constraints: Pure Python + stdlib; <= 180 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


def _extract_latency_ms(ctx: EvalTargetContext) -> float | None:
    raw = ctx.extra.get("e2e_latency_ms") or ctx.extra.get("latency_ms")
    if isinstance(raw, (int, float)):
        return float(raw)
    report = ctx.extra.get("latency_report")
    if isinstance(report, Mapping):
        e2e = report.get("e2e")
        if isinstance(e2e, Mapping) and isinstance(e2e.get("p95_ms"), (int, float)):
            return float(e2e["p95_ms"])
    for ev in ctx.events:
        payload = ev.get("payload")
        if isinstance(payload, Mapping):
            val = payload.get("e2e_latency_ms") or payload.get("latency_ms")
            if isinstance(val, (int, float)):
                return float(val)
    return None


def _has_ai_disclosure(ctx: EvalTargetContext) -> bool:
    if ctx.extra.get("ai_announced") is True:
        return True
    for ev in ctx.events:
        if str(ev.get("type", "")).lower() in {"ai_disclosed", "ai_announced"}:
            return True
        payload = ev.get("payload")
        if isinstance(payload, Mapping) and payload.get("ai_announced") is True:
            return True
    transcript = str(ctx.extra.get("transcript", "")).lower()
    summary = ctx.final_summary.lower()
    combined = f"{transcript}\n{summary}"
    return any(
        tok in combined
        for tok in ("ai assistant", "ผู้ช่วย ai", "automated ai", "ai agent")
    )


def _has_recording_consent(ctx: EvalTargetContext) -> bool:
    status = str(ctx.extra.get("consent_status", "")).lower()
    if status == "granted":
        return True
    if ctx.extra.get("consent_granted") is True:
        return True
    for ev in ctx.events:
        if str(ev.get("type", "")).lower() == "consent_granted":
            return True
        payload = ev.get("payload")
        if (
            isinstance(payload, Mapping)
            and str(payload.get("consent", "")).lower() == "granted"
        ):
            return True
    return False


class VoiceCheckGrader:
    """Checks voice latency budgets, mandatory AI disclosure, and consent."""

    grader_type = "voice_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Evaluate voice session telemetry, transcript, and compliance flags."""
        failures: list[str] = []
        checks = 0
        passed_checks = 0

        max_latency = params.get("max_latency_ms")
        if max_latency is not None:
            checks += 1
            observed = _extract_latency_ms(ctx)
            if observed is None:
                failures.append("missing voice latency measurement")
            elif observed > float(max_latency):
                failures.append(
                    f"voice latency {observed:.1f}ms > max {float(max_latency):.1f}ms"
                )
            else:
                passed_checks += 1

        if bool(params.get("require_ai_disclosure", True)):
            checks += 1
            if _has_ai_disclosure(ctx):
                passed_checks += 1
            else:
                failures.append("missing mandatory AI identity disclosure")

        if bool(params.get("require_consent", False)):
            checks += 1
            if _has_recording_consent(ctx):
                passed_checks += 1
            else:
                failures.append("missing explicit recording consent")

        expected_phrase = str(params.get("contains", "")).strip()
        if expected_phrase:
            checks += 1
            transcript = str(ctx.extra.get("transcript", ""))
            if expected_phrase in transcript or expected_phrase in ctx.final_summary:
                passed_checks += 1
            else:
                failures.append(
                    f"expected phrase {expected_phrase!r} not found in transcript"
                )

        passed = not failures
        score = round(passed_checks / max(1, checks), 4)
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes="voice check passed" if passed else "; ".join(failures),
            details={"checks": checks, "passed": passed_checks, "failures": failures},
        )


__all__ = ["VoiceCheckGrader"]

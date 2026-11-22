"""Plain-language Thai and English verification summary renderer.

Callers: FinishGate, UI/API response formatter.
Constraints: Never exaggerate passes; uncertain never counted as pass.
"""

from __future__ import annotations

from typing import Literal

from packages.agent_core.verify.confidence_calibration import CalibrationMetrics
from packages.agent_core.verify.telemetry import TelemetrySummary
from packages.contracts.verify import CheckOutcome, Verdict


def build_verification_report(
    verdict: Verdict,
    *,
    language: Literal["th", "en"] = "th",
    calibration: CalibrationMetrics | None = None,
    telemetry: TelemetrySummary | None = None,
) -> str:
    """Render an honest plain-language Thai or English verification summary."""
    total = len(verdict.per_item)
    passed = sum(1 for item in verdict.per_item if item.outcome == CheckOutcome.pass_)
    failed_items = [
        item for item in verdict.per_item if item.outcome == CheckOutcome.fail
    ]
    uncertain_items = [
        item for item in verdict.per_item if item.outcome == CheckOutcome.uncertain
    ]

    lines: list[str] = []
    if language == "th":
        lines.append(
            f"ตรวจ {total} ข้อ ผ่าน {passed} ข้อ "
            f"ไม่ผ่าน {len(failed_items)} ข้อ ไม่แน่ใจ {len(uncertain_items)} ข้อ "
            f"(ผลรวม: {verdict.overall.value})"
        )
        if failed_items:
            lines.append("รายการที่ไม่ผ่าน:")
            for item in failed_items:
                lines.append(f"- [{item.criterion_id}] {item.reason}")
        if uncertain_items:
            lines.append("รายการที่ไม่สามารถยืนยันได้ (ไม่นับว่าผ่าน):")
            for item in uncertain_items:
                lines.append(f"- [{item.criterion_id}] {item.reason}")
        if verdict.suggested_fixes:
            lines.append("ข้อเสนอแนะในการแก้ไข:")
            for fix in verdict.suggested_fixes:
                lines.append(f"- {fix}")
        if calibration is not None:
            lines.append(
                f"ความแม่นยำระบบ (ECE): {calibration.ece:.4f} | "
                f"เกณฑ์ไม่แน่ใจ: {calibration.recommended_uncertain_threshold:.2f}"
            )
        if telemetry is not None:
            lines.append(
                f"สถิติ: ผ่านครั้งแรก {telemetry.first_pass_rate:.1%}, "
                f"รอบแก้ไขเฉลี่ย {telemetry.avg_repair_rounds:.2f}, "
                f"ค่าใช้จ่ายรวม ${telemetry.total_cost_usd:.4f}"
            )
    else:
        lines.append(
            f"Checked {total} item(s): {passed} passed, "
            f"{len(failed_items)} failed, {len(uncertain_items)} uncertain "
            f"(overall: {verdict.overall.value})."
        )
        if failed_items:
            lines.append("Failed items:")
            for item in failed_items:
                lines.append(f"- [{item.criterion_id}] {item.reason}")
        if uncertain_items:
            lines.append("Uncertain items (not counted as pass):")
            for item in uncertain_items:
                lines.append(f"- [{item.criterion_id}] {item.reason}")
        if verdict.suggested_fixes:
            lines.append("Suggested fixes:")
            for fix in verdict.suggested_fixes:
                lines.append(f"- {fix}")
        if calibration is not None:
            lines.append(
                f"Calibration ECE: {calibration.ece:.4f} | "
                f"Threshold: {calibration.recommended_uncertain_threshold:.2f}"
            )
        if telemetry is not None:
            lines.append(
                f"Telemetry: first-pass {telemetry.first_pass_rate:.1%}, "
                f"avg repair rounds {telemetry.avg_repair_rounds:.2f}, "
                f"total cost ${telemetry.total_cost_usd:.4f}"
            )

    return "\n".join(lines)


__all__ = ["build_verification_report"]

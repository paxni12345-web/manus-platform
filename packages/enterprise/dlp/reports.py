"""DLP incident reporting that aggregates metadata without storing raw values."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.contracts.enterprise import DlpAction, DlpFinding, DlpScanPoint


@dataclass(frozen=True, slots=True)
class DlpIncidentSummaryItem:
    """Single non-sensitive DLP incident record."""

    rule_id: str
    category: str
    scan_point: DlpScanPoint
    action: DlpAction
    severity: str
    value_hash: str


@dataclass(frozen=True, slots=True)
class DlpIncidentReport:
    """Aggregated DLP report containing counts and hashes, never raw matched values."""

    org_id: str
    generated_at: datetime
    total_findings: int
    by_category: dict[str, int] = field(default_factory=dict)
    by_action: dict[str, int] = field(default_factory=dict)
    by_scan_point: dict[str, int] = field(default_factory=dict)
    items: tuple[DlpIncidentSummaryItem, ...] = ()


def build_dlp_report(
    org_id: str,
    findings: list[DlpFinding],
    *,
    generated_at: datetime | None = None,
) -> DlpIncidentReport:
    """Build a sanitized DLP incident summary report from DlpFinding records."""
    cat_counts: Counter[str] = Counter()
    act_counts: Counter[str] = Counter()
    sp_counts: Counter[str] = Counter()
    items: list[DlpIncidentSummaryItem] = []

    for f in findings:
        cat_counts[f.category] += 1
        act_counts[f.action.value] += 1
        sp_counts[f.scan_point.value] += 1
        items.append(
            DlpIncidentSummaryItem(
                rule_id=f.rule_id,
                category=f.category,
                scan_point=f.scan_point,
                action=f.action,
                severity=f.severity,
                value_hash=f.value_hash,
            )
        )

    return DlpIncidentReport(
        org_id=org_id,
        generated_at=generated_at or datetime.now(tz=UTC),
        total_findings=len(findings),
        by_category=dict(cat_counts),
        by_action=dict(act_counts),
        by_scan_point=dict(sp_counts),
        items=tuple(items),
    )


__all__ = ["DlpIncidentReport", "DlpIncidentSummaryItem", "build_dlp_report"]

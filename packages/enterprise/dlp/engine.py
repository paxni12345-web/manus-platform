"""Core DLP engine orchestrating classifiers, org policies, exceptions, and actions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.enterprise import (
    DlpAction,
    DlpFinding,
    DlpPolicy,
    DlpScanPoint,
)
from packages.enterprise.dlp.actions import DlpActionOutcome, apply_dlp_action
from packages.enterprise.dlp.classifiers import ClassifierMatch, DlpClassifier
from packages.enterprise.dlp.classifiers.financial import FinancialClassifier
from packages.enterprise.dlp.classifiers.pii_global import GlobalPiiClassifier
from packages.enterprise.dlp.classifiers.pii_th import ThaiPiiClassifier
from packages.enterprise.dlp.classifiers.secrets import SecretsClassifier
from packages.enterprise.dlp.classifiers.source_code import SourceCodeClassifier
from packages.enterprise.dlp.exceptions import ExceptionRegistry
from packages.enterprise.dlp.policies import highest_action, resolve_rule_for_category


@dataclass(frozen=True, slots=True)
class DlpScanResult:
    """Full result of a DLP scan at a specific scan point."""

    scan_point: DlpScanPoint
    findings: tuple[DlpFinding, ...]
    outcome: DlpActionOutcome


def default_classifiers() -> list[DlpClassifier]:
    """Return the default fast offline classifier suite."""
    return [
        ThaiPiiClassifier(),
        GlobalPiiClassifier(),
        SecretsClassifier(),
        SourceCodeClassifier(),
        FinancialClassifier(),
    ]


class DlpEngine:
    """Fast DLP engine evaluating org policies and returning redacted findings."""

    def __init__(
        self,
        classifiers: list[DlpClassifier] | None = None,
        exceptions: ExceptionRegistry | None = None,
    ) -> None:
        self._classifiers = (
            classifiers if classifiers is not None else default_classifiers()
        )
        self._exceptions = exceptions or ExceptionRegistry()

    def scan(
        self,
        text: str,
        policy: DlpPolicy,
        scan_point: DlpScanPoint,
        *,
        user_id: str | None = None,
        now: datetime | None = None,
    ) -> DlpScanResult:
        """Scan text using org policy and scan point; return redacted findings."""
        if not text:
            outcome = apply_dlp_action("", DlpAction.allow, [])
            return DlpScanResult(scan_point=scan_point, findings=(), outcome=outcome)

        raw_matches: list[ClassifierMatch] = []
        for clf in self._classifiers:
            raw_matches.extend(clf.classify(text))

        findings: list[DlpFinding] = []
        for match in raw_matches:
            if self._exceptions.is_exempted(
                policy.org_id,
                match.category,
                scan_point,
                user_id=user_id,
                now=now,
            ):
                continue
            rule = resolve_rule_for_category(policy, match.category, scan_point)
            rule_id = rule.rule_id if rule is not None else "default_policy"
            action = rule.action if rule is not None else policy.default_action
            severity = rule.severity if rule is not None else match.severity
            findings.append(
                DlpFinding(
                    rule_id=rule_id,
                    category=match.category,
                    scan_point=scan_point,
                    action=action,
                    severity=severity,
                    value_hash=match.value_hash,
                    redacted_preview=match.redacted_preview,
                    start_offset=match.start_offset,
                    end_offset=match.end_offset,
                )
            )

        effective_action = (
            highest_action([f.action for f in findings])
            if findings
            else DlpAction.allow
        )
        outcome = apply_dlp_action(text, effective_action, findings)
        return DlpScanResult(
            scan_point=scan_point,
            findings=tuple(findings),
            outcome=outcome,
        )


__all__ = ["DlpEngine", "DlpScanResult", "default_classifiers"]

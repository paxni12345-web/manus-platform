"""DLP (Data Loss Prevention) engine, policies, scan points, actions, and reports."""

from __future__ import annotations

from packages.enterprise.dlp.actions import DlpActionOutcome, apply_dlp_action
from packages.enterprise.dlp.engine import DlpEngine, DlpScanResult
from packages.enterprise.dlp.exceptions import DlpException, ExceptionRegistry
from packages.enterprise.dlp.policies import PolicyConflict, detect_policy_conflicts
from packages.enterprise.dlp.reports import DlpIncidentReport, build_dlp_report
from packages.enterprise.dlp.scan_points import DlpScanPointRouter

__all__ = [
    "DlpActionOutcome",
    "DlpEngine",
    "DlpException",
    "DlpIncidentReport",
    "DlpScanPointRouter",
    "DlpScanResult",
    "ExceptionRegistry",
    "PolicyConflict",
    "apply_dlp_action",
    "build_dlp_report",
    "detect_policy_conflicts",
]
